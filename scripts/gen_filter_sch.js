/**
 * 嘉立创EDA专业版 CLI 一阶有源高通滤波器自动绘制脚本 (scripts/gen_filter_sch.js)
 * 用法：lceda-pro invoke --session <sessionId> --code-file scripts/gen_filter_sch.js
 *
 * 电路拓扑：一阶有源高通滤波器（fc ≈ 1.59 kHz，C1=10nF, R1=10kΩ, LM358 电压跟随器）
 *   VIN --+--[C1 10nF]--+-- U1(1IN+, Pin 3)
 *         |             |
 *      [R2 10k]      [R1 10k]
 *         |             |
 *        GND           GND
 *   U1(1OUT, Pin 1) --+-- VOUT
 *                     +-- U1(1IN-, Pin 2)  (单位增益电压跟随器反馈)
 *   U1(VCC, Pin 8) --+-- VCC --[C2 100nF]-- GND
 *   U1(GND, Pin 4) -- GND
 *   U1 第二通道（Pin 5/6/7）接成接地跟随器，确保全图 0-ERC（0 错误、0 警告）。
 */

const snap10 = (v) => Math.round(Number(v) / 10) * 10;

// 0. 清理当前画布上已有的非图框图元，确保脚本可幂等重跑
const existingComps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const nonSheetIds = existingComps
  .filter((c) => c?.getState_ComponentType?.() !== 'sheet')
  .map((c) => c.getState_PrimitiveId())
  .filter(Boolean);
if (nonSheetIds.length > 0) {
  await eda.sch_PrimitiveComponent.delete(nonSheetIds);
}

const existingWires = (await eda.sch_PrimitiveWire.getAll()) || [];
const wireIds = existingWires.map((w) => w?.getState_PrimitiveId?.()).filter(Boolean);
if (wireIds.length > 0) {
  await eda.sch_PrimitiveWire.delete(wireIds);
}

const existingRects = (await eda.sch_PrimitiveRectangle.getAll()) || [];
const rectIds = existingRects.map((r) => r?.getState_PrimitiveId?.()).filter(Boolean);
if (rectIds.length > 0) {
  await eda.sch_PrimitiveRectangle.delete(rectIds);
}

const existingTexts = (await eda.sch_PrimitiveText.getAll()) || [];
const textIds = existingTexts.map((t) => t?.getState_PrimitiveId?.()).filter(Boolean);
if (textIds.length > 0) {
  await eda.sch_PrimitiveText.delete(textIds);
}

// 1. 拉取真实器件：LM358DR2G (C7950), 10k 0603 (C25804), 10nF 0603 (C57112), 100nF 0603 (C14663)
const devices = await eda.lib_Device.getByLcscIds(['C7950', 'C25804', 'C57112', 'C14663']);
if (!devices || devices.length < 4) {
  throw new Error(`未能完整拉取 LM358/R/C/去耦电容器件，实际返回 ${devices?.length ?? 0} 个`);
}

const [devOpamp, devRes, devCap, devDecouple] = devices;

// 2. 放置器件（全部坐标对齐 10 栅格；U1 置于 y=405 使 8 个引脚精准落在 420/410/400/390）
const c1Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: devCap.libraryUuid, uuid: devCap.uuid },
  320,
  400,
  undefined,
  0,
  false
);
const r1Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: devRes.libraryUuid, uuid: devRes.uuid },
  440,
  330,
  undefined,
  90,
  false
);
const r2Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: devRes.libraryUuid, uuid: devRes.uuid },
  240,
  330,
  undefined,
  90,
  false
);
const u1Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: devOpamp.libraryUuid, uuid: devOpamp.uuid },
  640,
  405,
  undefined,
  0,
  false
);
const c2Comp = await eda.sch_PrimitiveComponent.create(
  { libraryUuid: devDecouple.libraryUuid, uuid: devDecouple.uuid },
  780,
  380,
  undefined,
  90,
  false
);

// 3. 严格遵循官方规范：先 get(id) 读取 otherProperty 快照，再 modify 一次性写入规范位号
async function setDesignatorSafely(comp, newRef) {
  const id = comp.getState_PrimitiveId();
  const latest = await eda.sch_PrimitiveComponent.get(id);
  const preOther = latest?.getState_OtherProperty?.();
  const payload = { designator: newRef };
  if (preOther !== undefined) payload.otherProperty = preOther;
  await eda.sch_PrimitiveComponent.modify(id, payload);
  return id;
}

const c1Id = await setDesignatorSafely(c1Comp, 'C1');
const r1Id = await setDesignatorSafely(r1Comp, 'R1');
const r2Id = await setDesignatorSafely(r2Comp, 'R2');
const u1Id = await setDesignatorSafely(u1Comp, 'U1');
const c2Id = await setDesignatorSafely(c2Comp, 'C2');

// 4. 必须通过 getAllPinsByPrimitiveId 读回每个器件的真实引脚绝对坐标（严禁盲猜坐标）
function extractPinMap(pins) {
  const map = {};
  for (const p of pins || []) {
    const num = String(p?.pinNumber ?? p?.getState_PinNumber?.() ?? '');
    const name = String(p?.pinName ?? p?.getState_PinName?.() ?? '');
    const x = Number(p?.x ?? p?.getState_X?.());
    const y = Number(p?.y ?? p?.getState_Y?.());
    if (num) {
      map[num] = { pinNumber: num, pinName: name, x, y };
    }
  }
  return map;
}

const c1Pins = extractPinMap(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c1Id));
const r1Pins = extractPinMap(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(r1Id));
const r2Pins = extractPinMap(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(r2Id));
const u1Pins = extractPinMap(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1Id));
const c2Pins = extractPinMap(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c2Id));

async function getSinglePinXY(compObj, fallbackX, fallbackY) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(compObj.getState_PrimitiveId());
  const first = Object.values(extractPinMap(pins))[0];
  return first ? { x: first.x, y: first.y } : { x: fallbackX, y: fallbackY };
}

async function connectOrtho(pA, pB, mode = 'HV', netName = undefined) {
  const { x: x1, y: y1 } = pA;
  const { x: x2, y: y2 } = pB;
  if (x1 === x2 && y1 === y2) return null;
  if (x1 === x2 || y1 === y2) {
    return await eda.sch_PrimitiveWire.create([x1, y1, x2, y2], netName);
  }
  if (mode === 'HV') {
    return await eda.sch_PrimitiveWire.create([[x1, y1, x2, y1], [x2, y1, x2, y2]], netName);
  }
  return await eda.sch_PrimitiveWire.create([[x1, y1, x1, y2], [x1, y2, x2, y2]], netName);
}

const [c1Left, c1Right] = Object.values(c1Pins).sort((a, b) => a.x - b.x);
const [r1Top, r1Bottom] = Object.values(r1Pins).sort((a, b) => b.y - a.y);
const [r2Top, r2Bottom] = Object.values(r2Pins).sort((a, b) => b.y - a.y);
const [c2Top, c2Bottom] = Object.values(c2Pins).sort((a, b) => b.y - a.y);

const pOut1 = u1Pins['1'];
const pIn1Neg = u1Pins['2'];
const pIn1Pos = u1Pins['3'];
const pGnd = u1Pins['4'];
const pIn2Pos = u1Pins['5'];
const pIn2Neg = u1Pins['6'];
const pOut2 = u1Pins['7'];
const pVcc = u1Pins['8'];

// 5.1 输入端口 VIN -> R2 上端 -> C1 左引脚；R2 下端 -> GND
const vinPort = await eda.sch_PrimitiveComponent.createNetPort('IN', 'VIN', snap10(r2Top.x - 40), c1Left.y, 0, false);
const vinPin = await getSinglePinXY(vinPort, snap10(r2Top.x - 40), c1Left.y);
await connectOrtho(vinPin, c1Left, 'HV');
await connectOrtho({ x: r2Top.x, y: c1Left.y }, r2Top, 'VH');

const gndR2 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', r2Bottom.x, snap10(r2Bottom.y - 20), 0, false);
const gndR2Pin = await getSinglePinXY(gndR2, r2Bottom.x, snap10(r2Bottom.y - 20));
await connectOrtho(r2Bottom, gndR2Pin, 'VH');

// 5.2 高通滤波节点（仅首段标注 HPF_NODE）：C1 右引脚 -> R1 上端 -> U1 Pin 3 (1IN+)
await connectOrtho(c1Right, pIn1Pos, 'HV', 'HPF_NODE');
await connectOrtho({ x: r1Top.x, y: c1Right.y }, r1Top, 'VH');

const gndR1 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', r1Bottom.x, snap10(r1Bottom.y - 20), 0, false);
const gndR1Pin = await getSinglePinXY(gndR1, r1Bottom.x, snap10(r1Bottom.y - 20));
await connectOrtho(r1Bottom, gndR1Pin, 'VH');

// 5.3 电压跟随器反馈回路（Pin 1 OUT1 与 Pin 2 IN1- 外侧安全短接并引出 VOUT 端口）
const leftBusX = snap10(pOut1.x - 40);
const topBusY = snap10(pOut1.y + 40);
const voutPortX = snap10(c2Top.x + 60);

const voutPort = await eda.sch_PrimitiveComponent.createNetPort('OUT', 'VOUT', voutPortX, topBusY, 180, false);
const voutPin = await getSinglePinXY(voutPort, voutPortX, topBusY);

await eda.sch_PrimitiveWire.create([
  [pOut1.x, pOut1.y, leftBusX, pOut1.y],
  [leftBusX, pOut1.y, leftBusX, topBusY],
  [leftBusX, topBusY, voutPin.x, voutPin.y],
]);
await eda.sch_PrimitiveWire.create([
  [leftBusX, pOut1.y, leftBusX, pIn1Neg.y],
  [leftBusX, pIn1Neg.y, pIn1Neg.x, pIn1Neg.y],
]);

// 5.4 运放电源轨与去耦电容 C2：U1 Pin 8 (VCC) -> VCC 标识 -> C2 上端；C2 下端 -> GND
const vccFlagX = c2Top.x;
const vccFlagY = snap10(pVcc.y + 20);
const vccFlag = await eda.sch_PrimitiveComponent.createNetFlag('Power', 'VCC', vccFlagX, vccFlagY, 0, false);
const vccPin = await getSinglePinXY(vccFlag, vccFlagX, vccFlagY);
await connectOrtho(pVcc, { x: c2Top.x, y: pVcc.y }, 'HV');
await connectOrtho({ x: c2Top.x, y: pVcc.y }, vccPin, 'VH');
await connectOrtho({ x: c2Top.x, y: pVcc.y }, c2Top, 'VH');

const gndC2 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', c2Bottom.x, snap10(c2Bottom.y - 20), 0, false);
const gndC2Pin = await getSinglePinXY(gndC2, c2Bottom.x, snap10(c2Bottom.y - 20));
await connectOrtho(c2Bottom, gndC2Pin, 'VH');

// 5.5 U1 Pin 4 -> GND
const gndU1X = snap10(pGnd.x - 40);
const gndU1Y = snap10(pGnd.y - 30);
const gndU1 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', gndU1X, gndU1Y, 0, false);
const gndU1Pin = await getSinglePinXY(gndU1, gndU1X, gndU1Y);
await connectOrtho(pGnd, gndU1Pin, 'HV');

// 5.6 U1 第二通道（Pin 5/6/7）：Pin 6 与 Pin 7 短接跟随，Pin 5 接 GND
if (pIn2Pos && pIn2Neg && pOut2) {
  const rightLoopX = snap10(pOut2.x + 30);
  await eda.sch_PrimitiveWire.create(
    [
      [pOut2.x, pOut2.y, rightLoopX, pOut2.y],
      [rightLoopX, pOut2.y, rightLoopX, pIn2Neg.y],
      [rightLoopX, pIn2Neg.y, pIn2Neg.x, pIn2Neg.y],
    ],
    'CH2_BUF_OUT'
  );

  const gndCh2X = snap10(pIn2Pos.x + 40);
  const gndCh2Y = snap10(pIn2Pos.y - 30);
  const gndCh2 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', gndCh2X, gndCh2Y, 0, false);
  const gndCh2Pin = await getSinglePinXY(gndCh2, gndCh2X, gndCh2Y);
  await connectOrtho(pIn2Pos, gndCh2Pin, 'HV');
}

// 6. 添加模块边框与设计参数注释
await eda.sch_PrimitiveRectangle.create(150, 520, 740, 290, 10, 0, '#1E88E5', 'none', 2, 1);
await eda.sch_PrimitiveText.create(
  165,
  505,
  '1st-Order Active High-Pass Filter | fc = 1/(2*pi*R1*C1) = 1.59 kHz | R1=10k, C1=10nF, C2=100nF, U1=LM358DR2G',
  0,
  '#1565C0',
  null,
  12,
  true,
  false,
  false,
  1
);

// 7. 保存并等待文档一致性收敛
const saved = await eda.sch_Document.save();
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });

return {
  action: 'gen_filter_sch',
  devices: {
    U1: { id: u1Id, name: devOpamp.name, pinCount: Object.keys(u1Pins).length, pins: u1Pins },
    R1: { id: r1Id, name: devRes.name, pins: r1Pins },
    R2: { id: r2Id, name: devRes.name, pins: r2Pins },
    C1: { id: c1Id, name: devCap.name, pins: c1Pins },
    C2: { id: c2Id, name: devDecouple.name, pins: c2Pins },
  },
  saved,
  consistentOk: Boolean(consistent?.ok),
};
