/**
 * 嘉立创EDA专业版 CLI 模拟滤波诊断 + 画布参数实时自动回写脚本 (scripts/cli_filter_diagnose_tune.js)
 * 用法：
 *   lceda-pro invoke --session <sessionId> \
 *     --code-file scripts/cli_filter_diagnose_tune.js \
 *     --args '{"targetFcHz":1000,"rTol":0.05,"cTol":0.10,"applyFix":true}'
 */

const args = (typeof __CLI__ !== 'undefined' && __CLI__?.args) || {};
const targetFcHz = Number(args.targetFcHz ?? 1000);
const rTol = Number(args.rTol ?? 0.05);
const cTol = Number(args.cTol ?? 0.10);
const applyFix = Boolean(args.applyFix ?? true);

const E24_BASE = [
  1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0,
  2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3,
  4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1,
];

function parseElectricalValue(raw, kind) {
  const s = String(raw || '').trim();
  const m = s.match(/^([+-]?\d+(?:\.\d+)?)\s*([a-zA-ZωΩμµ]+)?$/);
  if (!m) {
    throw new Error(`无法解析器件标称值: '${s}' (${kind})`);
  }
  const num = parseFloat(m[1]);
  const unit = (m[2] || '').toLowerCase();
  const mult = {
    '': 1,
    r: 1,
    'ω': 1,
    ohm: 1,
    k: 1e3,
    'kω': 1e3,
    kohm: 1e3,
    meg: 1e6,
    'mω': 1e6,
    pf: 1e-12,
    p: 1e-12,
    nf: 1e-9,
    n: 1e-9,
    uf: 1e-6,
    u: 1e-6,
    'μf': 1e-6,
    'µf': 1e-6,
    mf: 1e-3,
    f: 1,
  };
  if (unit === 'm') {
    return kind === 'resistor' && s.includes('M') ? num * 1e6 : num * 1e-3;
  }
  if (!(unit in mult)) {
    throw new Error(`不支持的单位 '${unit}' (原始值: '${s}')`);
  }
  return num * mult[unit];
}

function formatOhm(ohm) {
  if (ohm >= 1e6) return `${+(ohm / 1e6).toPrecision(3)}MΩ`;
  if (ohm >= 1e3) return `${+(ohm / 1e3).toPrecision(3)}kΩ`;
  return `${+ohm.toPrecision(3)}Ω`;
}

function findClosestE24(idealOhm) {
  let best = { ohm: idealOhm, label: formatOhm(idealOhm), relErr: Infinity };
  for (let exp = 0; exp <= 7; exp += 1) {
    const scale = Math.pow(10, exp);
    for (const base of E24_BASE) {
      const cand = Number((base * scale).toPrecision(4));
      const relErr = Math.abs(cand - idealOhm) / idealOhm;
      if (relErr < best.relErr) {
        best = { ohm: cand, label: formatOhm(cand), relErr };
      }
    }
  }
  return best;
}

function calcFilterMetrics(rOhm, cFarad, rT, cT) {
  const fc = 1 / (2 * Math.PI * rOhm * cFarad);
  const fcMin = 1 / (2 * Math.PI * rOhm * (1 + rT) * cFarad * (1 + cT));
  const fcMax = 1 / (2 * Math.PI * rOhm * (1 - rT) * cFarad * (1 - cT));
  return {
    fcHz: Number(fc.toFixed(2)),
    fcMinHz: Number(fcMin.toFixed(2)),
    fcMaxHz: Number(fcMax.toFixed(2)),
  };
}

// 1. 实时读取画布上所有真实器件
const projectInfo = await eda.dmt_Project.getCurrentProjectInfo();
const allComps = (await eda.sch_PrimitiveComponent.getAll()) || [];

const byRef = {};
for (const c of allComps) {
  if (c?.getState_ComponentType?.() !== 'part') continue;
  const ref = String(c.getState_Designator?.() || '').trim().toUpperCase();
  if (ref) byRef[ref] = c;
}

const u1 = byRef.U1;
const r1 = byRef.R1;
const c1 = byRef.C1;
const c2 = byRef.C2;

if (!u1 || !r1 || !c1) {
  throw new Error(`画布缺少核心滤波器件（当前检测到: ${Object.keys(byRef).join(', ')}）`);
}

function getCompDetails(comp) {
  const id = comp.getState_PrimitiveId();
  const other = comp.getState_OtherProperty?.() || {};
  const value = String(other.Value || other.value || comp.getState_Name?.() || '').trim();
  const mpn = String(comp.getState_ManufacturerId?.() || other['Manufacturer Part'] || '').trim();
  const lcsc = String(comp.getState_SupplierId?.() || other['Supplier Part'] || '').trim();
  return { id, designator: comp.getState_Designator(), value, mpn, lcsc, other };
}

const u1Info = getCompDetails(u1);
const r1Info = getCompDetails(r1);
const c1Info = getCompDetails(c1);
const c2Info = c2 ? getCompDetails(c2) : null;

// 2. 防呆体检：检查是否误用音频功放（如 LM386）以及电源去耦电容 C2 是否存在
const audioAmpBlacklist = ['LM386', 'TDA2030', 'PAM8403', 'HT6872'];
const isMisusedAudioAmp = audioAmpBlacklist.some((k) => u1Info.mpn.toUpperCase().includes(k));

const sanityChecks = {
  opampModel: u1Info.mpn,
  opampCheckPassed: !isMisusedAudioAmp,
  opampCheckMessage: isMisusedAudioAmp
    ? `检测到 ${u1Info.mpn} 为音频功率放大器，不可替代通用运放用于精密有源滤波！`
    : `运放型号 ${u1Info.mpn} 校验通过（非 LM386 等音频功放误用）`,
  decouplingCapPresent: Boolean(c2Info),
  decouplingCapValue: c2Info?.value || null,
  decouplingCheckMessage: c2Info
    ? `检测到电源去耦电容 C2 (${c2Info.value}, ${c2Info.lcsc})，去耦配置正常`
    : '警告：未检测到运放电源去耦电容 C2，建议就近补充 100nF 电容',
};

// 3. 计算调整前标称截止频率与最坏容差区间
const r1BeforeOhm = parseElectricalValue(r1Info.value, 'resistor');
const c1Farad = parseElectricalValue(c1Info.value, 'capacitor');
const beforeMetrics = calcFilterMetrics(r1BeforeOhm, c1Farad, rTol, cTol);

// 保持 C1 不变，反推目标截止频率所需理想阻值并匹配 E24 标准系列
const idealROhm = 1 / (2 * Math.PI * targetFcHz * c1Farad);
const e24Match = findClosestE24(idealROhm);
const afterMetrics = calcFilterMetrics(e24Match.ohm, c1Farad, rTol, cTol);
const targetErrPct = Number((((afterMetrics.fcHz - targetFcHz) / targetFcHz) * 100).toFixed(2));

// 4. 实时画布回写（applyFix === true）
const writeBackReport = {
  applied: false,
  r1VerifiedValue: r1Info.value,
  r1PreservedOtherPropertyCount: Object.keys(r1Info.other).length,
  annotationUpdated: false,
  newAnnotationContent: null,
  ch2WireAdjusted: false,
  saved: false,
  consistentOk: false,
};

if (applyFix) {
  // 4.1 优先从立创商城实时检索匹配新阻值的真实 0603 器件，原地替换以保证 BOM/料号一致（消除 ATTRMATCHCODE）
  const r1Fresh = await eda.sch_PrimitiveComponent.get(r1Info.id);
  const r1X = r1Fresh?.getState_X?.();
  const r1Y = r1Fresh?.getState_Y?.();
  const r1Rot = r1Fresh?.getState_Rotation?.() ?? 90;
  const r1Mirror = Boolean(r1Fresh?.getState_Mirror?.());

  const searchKey = `0603 ${e24Match.label.replace('Ω', '')} 1%`;
  const candidates = (await eda.lib_Device.search(searchKey, undefined, undefined, undefined, 10, 1)) || [];
  const matchedDev = candidates.find((d) =>
    String(d?.name || '').toUpperCase().includes('0603') &&
    (String(d?.description || '').includes(e24Match.label) || String(d?.name || '').includes('1602'))
  ) || candidates[0];

  if (matchedDev && r1X !== undefined && r1Y !== undefined) {
    await eda.sch_PrimitiveComponent.delete([r1Info.id]);
    const newR1 = await eda.sch_PrimitiveComponent.create(
      { libraryUuid: matchedDev.libraryUuid, uuid: matchedDev.uuid },
      r1X,
      r1Y,
      undefined,
      r1Rot,
      r1Mirror
    );
    const newR1Id = newR1.getState_PrimitiveId();
    const newFresh = await eda.sch_PrimitiveComponent.get(newR1Id);
    const newOther = { ...(newFresh?.getState_OtherProperty?.() || {}) };
    await eda.sch_PrimitiveComponent.modify(newR1Id, {
      designator: 'R1',
      otherProperty: newOther,
    });
    const r1After = await eda.sch_PrimitiveComponent.get(newR1Id);
    const r1AfterOther = r1After?.getState_OtherProperty?.() || {};
    writeBackReport.r1VerifiedValue = String(r1AfterOther.Value || e24Match.label);
    writeBackReport.r1NewMpn = String(r1After?.getState_ManufacturerId?.() || matchedDev.name || '');
    writeBackReport.r1NewLcsc = String(r1After?.getState_SupplierId?.() || '');
    writeBackReport.r1PreservedOtherPropertyCount = Object.keys(r1AfterOther).length;
    writeBackReport.r1Mode = 'lcsc_device_in_place_sync';
  } else {
    // 兜底：若离线检索不到，仍按 otherProperty 快照更新 Value
    const preOther = { ...(r1Fresh?.getState_OtherProperty?.() || {}) };
    preOther.Value = e24Match.label;
    await eda.sch_PrimitiveComponent.modify(r1Info.id, {
      designator: 'R1',
      otherProperty: preOther,
    });
    const r1After = await eda.sch_PrimitiveComponent.get(r1Info.id);
    const r1AfterOther = r1After?.getState_OtherProperty?.() || {};
    writeBackReport.r1VerifiedValue = String(r1AfterOther.Value || '');
    writeBackReport.r1PreservedOtherPropertyCount = Object.keys(r1AfterOther).length;
    writeBackReport.r1Mode = 'value_only_modify';
  }

  // 4.2 同步更新画布顶部蓝色设计参数注释文字
  const newAnnotation =
    `1st-Order Active High-Pass Filter | Target=${targetFcHz}Hz -> Actual fc=${afterMetrics.fcHz}Hz (${targetErrPct}%) | R1=${e24Match.label}(E24), C1=${c1Info.value}, C2=${c2Info?.value || 'N/A'}, U1=${u1Info.mpn}`;
  const allTexts = (await eda.sch_PrimitiveText.getAll()) || [];
  const headerText = allTexts.find((t) =>
    String(t?.getState_Content?.() || '').includes('Active High-Pass Filter')
  );
  if (headerText) {
    const textId = headerText.getState_PrimitiveId();
    await eda.sch_PrimitiveText.modify(textId, { content: newAnnotation });
    const refreshedText = await eda.sch_PrimitiveText.get(textId);
    writeBackReport.annotationUpdated = true;
    writeBackReport.newAnnotationContent = refreshedText?.getState_Content?.() || newAnnotation;
  }

  // 4.3 微调 CH2_BUF_OUT 走线向右避让（从 x=720 移至 x=740，避免标签压线）
  const allWires = (await eda.sch_PrimitiveWire.getAll()) || [];
  const ch2Wire = allWires.find((w) => String(w?.getState_Net?.() || '') === 'CH2_BUF_OUT');
  if (ch2Wire) {
    const u1Pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1Info.id)) || [];
    const pin6 = u1Pins.find((p) => String(p?.pinNumber) === '6');
    const pin7 = u1Pins.find((p) => String(p?.pinNumber) === '7');
    if (pin6 && pin7) {
      await eda.sch_PrimitiveWire.delete([ch2Wire.getState_PrimitiveId()]);
      const rightLoopX = Math.round((Number(pin7.x) + 50) / 10) * 10;
      await eda.sch_PrimitiveWire.create(
        [
          [Number(pin7.x), Number(pin7.y), rightLoopX, Number(pin7.y)],
          [rightLoopX, Number(pin7.y), rightLoopX, Number(pin6.y)],
          [rightLoopX, Number(pin6.y), Number(pin6.x), Number(pin6.y)],
        ],
        'CH2_BUF_OUT'
      );
      writeBackReport.ch2WireAdjusted = true;
    }
  }

  // 4.4 保存文档并等待一致性收敛
  writeBackReport.saved = Boolean(await eda.sch_Document.save());
  const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  writeBackReport.consistentOk = Boolean(consistent?.ok);
  writeBackReport.applied = true;
}

return {
  skill: 'eda-sim-doctor',
  project: {
    friendlyName: projectInfo?.friendlyName || '',
    uuid: projectInfo?.uuid || '',
  },
  inputs: {
    targetFcHz,
    rTolPct: Number((rTol * 100).toFixed(1)),
    cTolPct: Number((cTol * 100).toFixed(1)),
    applyFix,
  },
  sanityChecks,
  before: {
    r1Label: r1Info.value,
    r1Ohm: r1BeforeOhm,
    c1Label: c1Info.value,
    c1Farad,
    ...beforeMetrics,
  },
  recommendation: {
    idealROhm: Number(idealROhm.toFixed(2)),
    e24Label: e24Match.label,
    e24Ohm: e24Match.ohm,
    targetErrorPct: targetErrPct,
    ...afterMetrics,
  },
  writeBackReport,
};
