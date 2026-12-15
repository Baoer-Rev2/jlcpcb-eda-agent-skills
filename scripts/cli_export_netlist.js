/**
 * 嘉立创EDA专业版 CLI 真实网表导出脚本 (scripts/cli_export_netlist.js)
 * 用法：lceda-pro invoke --session <sessionId> --code-file scripts/cli_export_netlist.js
 */

await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });

const netlistFile = await eda.sch_ManufactureData.getNetlistFile('active_hpf_netlist', 'Protel2');
if (!netlistFile) {
  throw new Error('getNetlistFile 返回空值，请检查原理图是否满足网表导出条件');
}

const content = typeof netlistFile.text === 'function' ? await netlistFile.text() : '';
return {
  fileName: netlistFile.name,
  fileSize: netlistFile.size,
  netlistType: 'Protel2',
  content,
};
