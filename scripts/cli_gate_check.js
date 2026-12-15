/**
 * 嘉立创EDA专业版 CLI 真实原理图急救门禁脚本 (scripts/cli_gate_check.js)
 * 用法：lceda-pro invoke --session <sessionId> --code-file scripts/cli_gate_check.js
 *
 * 功能：
 * 1. 保存当前原理图文档并等待全部文档画布一致性收敛；
 * 2. 运行官方严格模式 DRC 检查（includeVerboseError=true），采集真实违规明细；
 * 3. 扫描画布全部器件，识别带 `?` 的未编号位号（如 USB?、U?、R?、C?、LED?）；
 * 4. 输出结构化门禁 JSON（若存在未编号位号或 DRC error/fatalError，强制返回 GATE_BLOCKED）。
 */

const projectInfo = await eda.dmt_Project.getCurrentProjectInfo();

// 1. 保存当前原理图并等待文档一致性收敛
const saved = await eda.sch_Document.save();
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });

// 2. 运行真实 DRC 详细模式检查（不弹窗，返回违规数组）
const drcViolationsRaw = await eda.sch_Drc.check(true, false, true);
const drcViolations = Array.isArray(drcViolationsRaw) ? drcViolationsRaw : [];

let fatalCount = 0;
let errorCount = 0;
let warnCount = 0;
const normalizedViolations = drcViolations.map((v, idx) => {
  if (typeof v === 'string') {
    errorCount += 1;
    return { index: idx, type: 'error', message: v };
  }
  const t = String(v?.type || v?.level || 'error').toLowerCase();
  if (t.includes('fatal')) fatalCount += 1;
  else if (t.includes('warn')) warnCount += 1;
  else errorCount += 1;
  return {
    index: idx,
    type: v?.type || 'unknown',
    name: v?.name || v?.rule || '',
    message: v?.message || v?.description || v?.reason || JSON.stringify(v),
    raw: v,
  };
});

// 3. 扫描原理图全部器件，揪出带 `?` 的未编号位号
const allComps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const componentInventory = [];
const unannotatedComponents = [];

for (const comp of allComps) {
  const primitiveId = comp?.getState_PrimitiveId?.() || '';
  const componentType = comp?.getState_ComponentType?.() || '';
  const designator = String(comp?.getState_Designator?.() || '');
  const name = String(comp?.getState_Name?.() || '');
  const manufacturerId = String(comp?.getState_ManufacturerId?.() || '');
  const supplierId = String(comp?.getState_SupplierId?.() || '');

  const item = {
    primitiveId,
    componentType,
    designator,
    name,
    manufacturerId,
    supplierId,
  };
  componentInventory.push(item);

  if (designator.includes('?')) {
    unannotatedComponents.push(item);
  }
}

// 4. 门禁裁决：存在未编号位号 或 DRC 存在 fatalError/error 或 存在任意违规时阻断导出
const blockReasons = [];
if (unannotatedComponents.length > 0) {
  blockReasons.push(
    `检出 ${unannotatedComponents.length} 个未编号位号器件: ${unannotatedComponents.map((c) => `${c.designator}(${c.name})`).join(', ')}`
  );
}
if (fatalCount > 0 || errorCount > 0) {
  blockReasons.push(`官方 DRC 检出 ${fatalCount} 个致命错误、${errorCount} 个错误`);
}
if (warnCount > 0) {
  blockReasons.push(`官方 DRC 检出 ${warnCount} 个警告（严格模式需人工复核或修复）`);
}

const gateStatus =
  unannotatedComponents.length > 0 || fatalCount > 0 || errorCount > 0 || drcViolations.length > 0
    ? 'GATE_BLOCKED'
    : 'GATE_OPEN_READY_FOR_EXPORT';

return {
  skill: 'eda-multi-model-gate',
  project: {
    friendlyName: projectInfo?.friendlyName || '',
    uuid: projectInfo?.uuid || '',
  },
  documentState: {
    saved,
    consistentOk: Boolean(consistent?.ok),
    consistentTimeout: Boolean(consistent?.timeout),
  },
  gateStatus,
  blockExportBomAndGerber: gateStatus === 'GATE_BLOCKED',
  blockReasons,
  summary: {
    totalComponents: componentInventory.length,
    unannotatedCount: unannotatedComponents.length,
    drcTotalViolations: normalizedViolations.length,
    drcFatalCount: fatalCount,
    drcErrorCount: errorCount,
    drcWarnCount: warnCount,
  },
  unannotatedComponents,
  drcViolations: normalizedViolations,
  componentInventory,
};
