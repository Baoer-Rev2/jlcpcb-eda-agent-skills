/**
 * 嘉立创EDA专业版 CLI：新建第二张原理图页 P2（不触碰 P1），绘制 MSPM0G3507 ↔ TB6612FNG
 * 7 路核心控制接口并导出真实 Protel2 网表 (scripts/gen_mcu_motor_sch.js)
 *
 * 7 路核心控制网络：
 *   PA12 <--> PWMA  (Net: PA12_PWMA)
 *   PA8  <--> AIN1  (Net: PA8_AIN1)
 *   PA9  <--> AIN2  (Net: PA9_AIN2)
 *   PB24 <--> STBY  (Net: PB24_STBY)
 *   PB18 <--> BIN1  (Net: PB18_BIN1)
 *   PA7  <--> BIN2  (Net: PA7_BIN2)
 *   PA13 <--> PWMB  (Net: PA13_PWMB)
 */

const snap10 = (v) => Math.round(Number(v) / 10) * 10;

// 1. 获取当前工程与原理图信息，定位或新建第二张图页 P2（绝不清空 P1）
await eda.dmt_Project.waitForReady();
const boards = await eda.dmt_Board.getAllBoardsInfo();
const sch = boards?.[0]?.schematic;
if (!sch?.uuid) {
  throw new Error('未在当前工程中找到原理图对象');
}

let pages = sch.page || [];
let p2 = pages.length >= 2 ? pages[1] : null;
if (!p2) {
  const p2Uuid = await eda.dmt_Schematic.createSchematicPage(sch.uuid);
  if (!p2Uuid) throw new Error('创建第二张原理图页 P2 失败');
  await eda.dmt_Project.waitForReady();
  const refreshedSch = await eda.dmt_Schematic.getSchematicInfo(sch.uuid);
  pages = refreshedSch?.page || [];
  p2 = pages.find((p) => p.uuid === p2Uuid) || pages[pages.length - 1];
}

// 打开并激活 P2 画布（P1 保持完全不动）
const tabId = await eda.dmt_EditorControl.openDocument(p2.uuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId))) {
  throw new Error(`打开第二张原理图页 ${p2.name} 失败`);
}

// 仅清理 P2 本页可能残留的非图框图元（保证 P2 幂等重跑）
const existingComps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const nonSheetIds = existingComps
  .filter((c) => c?.getState_ComponentType?.() !== 'sheet')
  .map((c) => c.getState_PrimitiveId())
  .filter(Boolean);
if (nonSheetIds.length > 0) await eda.sch_PrimitiveComponent.delete(nonSheetIds);

const existingWires = (await eda.sch_PrimitiveWire.getAll()) || [];
const wireIds = existingWires.map((w) => w?.getState_PrimitiveId?.()).filter(Boolean);
if (wireIds.length > 0) await eda.sch_PrimitiveWire.delete(wireIds);

const existingRects = (await eda.sch_PrimitiveRectangle.getAll()) || [];
const rectIds = existingRects.map((r) => r?.getState_PrimitiveId?.()).filter(Boolean);
if (rectIds.length > 0) await eda.sch_PrimitiveRectangle.delete(rectIds);

const existingTexts = (await eda.sch_PrimitiveText.getAll()) || [];
const textIds = existingTexts.map((t) => t?.getState_PrimitiveId?.()).filter(Boolean);
if (textIds.length > 0) await eda.sch_PrimitiveText.delete(textIds);

// 2. 从官方立创商城精准检索单排 1x8P 2.54mm 排针（避免双排 2x4 引脚分居两侧导致穿体）
const searchQueries = ['Header-Male-2.54_1x8', '2.54 1*8P', 'PinHeader 1x8'];
let hdrDev = null;
for (const q of searchQueries) {
  const cands = (await eda.lib_Device.search(q, undefined, undefined, undefined, 15, 1)) || [];
  hdrDev = cands.find((d) => {
    const n = String(d?.name || '');
    return /1[xX\*×]8|1x8|1\*8/i.test(n) && !/2[xX\*×]4/i.test(n);
  });
  if (hdrDev) break;
}
if (!hdrDev) {
  const byId = await eda.lib_Device.getByLcscIds(['C492407', 'C2897409', 'C2685143']);
  hdrDev = byId?.[0] || null;
}
if (!hdrDev) {
  throw new Error('未能从官方器件库检索到单排 1x8P 2.54mm 排针器件');
}

// 3. 在 P2 左侧放置 J1（MSPM0G3507 控制端），右侧放置 J2（TB6612FNG 驱动端，水平镜像使引脚面对面）
const j1Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: hdrDev.libraryUuid, uuid: hdrDev.uuid },
  300,
  400,
  undefined,
  0,
  false
);
const j2Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: hdrDev.libraryUuid, uuid: hdrDev.uuid },
  640,
  400,
  undefined,
  0,
  true
);

async function setDesignatorAndDesc(comp, newRef, descValue) {
  const id = comp.getState_PrimitiveId();
  const latest = await eda.sch_PrimitiveComponent.get(id);
  const preOther = { ...(latest?.getState_OtherProperty?.() || {}) };
  preOther.Value = descValue;
  await eda.sch_PrimitiveComponent.modify(id, {
    designator: newRef,
    otherProperty: preOther,
  });
  return id;
}

const j1Id = await setDesignatorAndDesc(j1Comp, 'J1', 'MSPM0G3507_CTRL_8P');
const j2Id = await setDesignatorAndDesc(j2Comp, 'J2', 'TB6612FNG_DRV_8P');

// 4. 读回 J1 与 J2 的真实引脚绝对坐标
function extractPinsByNum(pins) {
  const map = {};
  for (const p of pins || []) {
    const num = String(p?.pinNumber ?? p?.getState_PinNumber?.() ?? '');
    if (num) {
      map[num] = {
        pinNumber: num,
        pinName: String(p?.pinName ?? p?.getState_PinName?.() ?? ''),
        x: Number(p?.x ?? p?.getState_X?.()),
        y: Number(p?.y ?? p?.getState_Y?.()),
      };
    }
  }
  return map;
}

const j1Pins = extractPinsByNum(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(j1Id));
const j2Pins = extractPinsByNum(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(j2Id));

// 5. 逐引脚正交连通 7 路 MSPM0G3507 ↔ TB6612 控制网络 + 第 8 脚公共 GND
const signalDefs = [
  { pin: '1', net: 'PA12_PWMA' },
  { pin: '2', net: 'PA8_AIN1' },
  { pin: '3', net: 'PA9_AIN2' },
  { pin: '4', net: 'PB24_STBY' },
  { pin: '5', net: 'PB18_BIN1' },
  { pin: '6', net: 'PA7_BIN2' },
  { pin: '7', net: 'PA13_PWMB' },
];

for (const sig of signalDefs) {
  const pA = j1Pins[sig.pin];
  const pB = j2Pins[sig.pin];
  if (!pA || !pB) {
    throw new Error(`缺少引脚 ${sig.pin} 坐标: J1=${Boolean(pA)}, J2=${Boolean(pB)}`);
  }
  if (pA.y === pB.y) {
    await eda.sch_PrimitiveWire.create([pA.x, pA.y, pB.x, pB.y], sig.net);
  } else {
    const midX = snap10((pA.x + pB.x) / 2);
    await eda.sch_PrimitiveWire.create(
      [
        [pA.x, pA.y, midX, pA.y],
        [midX, pA.y, midX, pB.y],
        [midX, pB.y, pB.x, pB.y],
      ],
      sig.net
    );
  }
}

// Pin 8 公共参考地 GND
const pA8 = j1Pins['8'];
const pB8 = j2Pins['8'];
if (pA8 && pB8) {
  const midX8 = snap10((pA8.x + pB8.x) / 2);
  await eda.sch_PrimitiveWire.create([pA8.x, pA8.y, pB8.x, pB8.y]);
  const gndY = snap10(pA8.y - 30);
  const gndFlag = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', midX8, gndY, 0, false);
  const gndPins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(gndFlag.getState_PrimitiveId());
  const gndPin = gndPins?.[0] ? { x: Number(gndPins[0].x), y: Number(gndPins[0].y) } : { x: midX8, y: gndY };
  await eda.sch_PrimitiveWire.create([midX8, pA8.y, gndPin.x, gndPin.y]);
}

// 6. 添加模块边框与说明注释
await eda.sch_PrimitiveRectangle.create(200, 500, 540, 220, 10, 0, '#2E7D32', 'none', 2, 1);
await eda.sch_PrimitiveText.create(
  215,
  485,
  'P2: MSPM0G3507 <-> TB6612FNG 7-Ch Motor Control Bridge (PA12/PA8/PA9/PB24/PB18/PA7/PA13)',
  0,
  '#1B5E20',
  null,
  12,
  true,
  false,
  false,
  1
);

// 7. 保存并等待一致性收敛，随后运行 DRC 并导出真实 Protel2 网表
const saved = await eda.sch_Document.save();
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
const drcViolations = (await eda.sch_Drc.check(true, false, true)) || [];

const netlistFile = await eda.sch_ManufactureData.getNetlistFile('mspm0_tb6612_netlist', 'Protel2');
if (!netlistFile) {
  throw new Error('getNetlistFile 返回空值');
}
const netlistText = typeof netlistFile.text === 'function' ? await netlistFile.text() : '';

return {
  action: 'gen_mcu_motor_sch',
  pageName: p2.name,
  pageUuid: p2.uuid,
  headerDevice: hdrDev.name,
  saved,
  consistentOk: Boolean(consistent?.ok),
  drcViolationCount: Array.isArray(drcViolations) ? drcViolations.length : -1,
  drcViolations,
  netlistFileName: netlistFile.name,
  netlistSize: netlistFile.size,
  netlistText,
};
