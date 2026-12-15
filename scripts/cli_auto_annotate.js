/**
 * 嘉立创EDA专业版 CLI 一键自动重编位号脚本 (scripts/cli_auto_annotate.js)
 * 用法：lceda-pro invoke --session <sessionId> --code-file scripts/cli_auto_annotate.js
 *
 * 功能：
 * 1. 扫描画布全部器件，收集已有合法编号，避免冲突；
 * 2. 对所有带 `?` 的器件按前缀（如 U、R、C、LED、USB 等）自动顺序分配新位号；
 * 3. 严格遵循官方 API 规范：先 get(id) 读取 getState_OtherProperty() 快照，
 *    再调用 eda.sch_PrimitiveComponent.modify(id, { designator: newRef, otherProperty: pre }) 写回，
 *    防止丢失器件原有属性；
 * 4. 保存文档并重新读回全部器件最新位号清单。
 */

const projectInfo = await eda.dmt_Project.getCurrentProjectInfo();
const allComps = (await eda.sch_PrimitiveComponent.getAll()) || [];

// 收集已占用的编号（如 U1、R1），确保自动编号绝不与已有器件冲突
const usedByPrefix = new Map();
const pendingTargets = [];

for (const comp of allComps) {
  const id = comp?.getState_PrimitiveId?.() || '';
  const designator = String(comp?.getState_Designator?.() || '').trim();
  const name = String(comp?.getState_Name?.() || '').trim();
  const componentType = String(comp?.getState_ComponentType?.() || '').trim();
  const x = Number(comp?.getState_X?.() ?? 0);
  const y = Number(comp?.getState_Y?.() ?? 0);

  if (!id || !designator) continue;

  if (designator.includes('?')) {
    const prefixMatch = designator.match(/^([A-Za-z_]+)/);
    const prefix = prefixMatch ? prefixMatch[1].toUpperCase() : 'U';
    pendingTargets.push({ id, oldDesignator: designator, prefix, name, componentType, x, y });
  } else {
    const existingMatch = designator.match(/^([A-Za-z_]+)(\d+)$/);
    if (existingMatch) {
      const prefix = existingMatch[1].toUpperCase();
      const num = parseInt(existingMatch[2], 10);
      if (!usedByPrefix.has(prefix)) usedByPrefix.set(prefix, new Set());
      usedByPrefix.get(prefix).add(num);
    }
  }
}

// 按从左到右、从上到下排序，保证编号顺序直观可读
pendingTargets.sort((a, b) => (a.prefix.localeCompare(b.prefix) || a.x - b.x || a.y - b.y));

function allocateNextRef(prefix) {
  if (!usedByPrefix.has(prefix)) usedByPrefix.set(prefix, new Set());
  const used = usedByPrefix.get(prefix);
  let seq = 1;
  while (used.has(seq)) seq += 1;
  used.add(seq);
  return `${prefix}${seq}`;
}

const modifiedRecords = [];
const failedRecords = [];

for (const target of pendingTargets) {
  const newRef = allocateNextRef(target.prefix);
  try {
    // 严格按官方规范：先 get(id) 读取 getState_OtherProperty() 快照，再随 designator 一并写回
    const current = await eda.sch_PrimitiveComponent.get(target.id);
    if (!current) {
      throw new Error(`无法通过 get('${target.id}') 获取器件对象`);
    }
    const preOtherProperty = current.getState_OtherProperty?.();
    const modifyPayload = { designator: newRef };
    if (preOtherProperty !== undefined) {
      modifyPayload.otherProperty = preOtherProperty;
    }

    await eda.sch_PrimitiveComponent.modify(target.id, modifyPayload);

    // 修改后重新 get() 读回画布最新值校验
    const refreshed = await eda.sch_PrimitiveComponent.get(target.id);
    const actualDesignator = String(refreshed?.getState_Designator?.() || '');
    const actualOtherPropKeys = Object.keys(refreshed?.getState_OtherProperty?.() || {});

    modifiedRecords.push({
      primitiveId: target.id,
      name: target.name,
      oldDesignator: target.oldDesignator,
      newDesignator: newRef,
      verifiedDesignator: actualDesignator,
      verifiedMatch: actualDesignator === newRef,
      preservedOtherPropertyCount: actualOtherPropKeys.length,
    });
  } catch (err) {
    failedRecords.push({
      primitiveId: target.id,
      name: target.name,
      oldDesignator: target.oldDesignator,
      targetDesignator: newRef,
      error: String(err?.message || err),
    });
  }
}

// 保存文档并等待一致性收敛
const saved = await eda.sch_Document.save();
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });

// 读回全部器件的最新位号清单
const updatedComps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const latestDesignators = updatedComps
  .map((c) => ({
    primitiveId: c?.getState_PrimitiveId?.() || '',
    componentType: c?.getState_ComponentType?.() || '',
    designator: String(c?.getState_Designator?.() || ''),
    name: String(c?.getState_Name?.() || ''),
  }))
  .sort((a, b) => a.designator.localeCompare(b.designator, undefined, { numeric: true }));

const remainingUnannotated = latestDesignators.filter((c) => c.designator.includes('?'));

return {
  skill: 'eda-multi-model-gate',
  action: 'auto_annotate',
  project: {
    friendlyName: projectInfo?.friendlyName || '',
    uuid: projectInfo?.uuid || '',
  },
  saved,
  consistentOk: Boolean(consistent?.ok),
  annotatedCount: modifiedRecords.length,
  failedCount: failedRecords.length,
  remainingUnannotatedCount: remainingUnannotated.length,
  modifiedRecords,
  failedRecords,
  latestDesignators,
};
