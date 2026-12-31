// Loaded before the app: the clock of this process shows what the check sets, not the real time.
const RealDate = Date;
let now = Number(process.env.START_TIME ?? RealDate.now());
export const setTime = (t) => { now = t; };
globalThis.Date = class Date extends RealDate {
  constructor(...args) { super(...(args.length ? args : [now])); }
  static now() { return now; }
};
if (process.env.SERVER_CHILD) process.on("message", (m) => { setTime(m.time); process.send({ time: m.time }); });
