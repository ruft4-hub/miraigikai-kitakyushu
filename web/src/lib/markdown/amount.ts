const shifts = { 円: 0, 千円: 3, 万円: 4, 億円: 8 };
export type Unit = keyof typeof shifts;

const number = String.raw`(?:\d{1,3}(?:,\d{3})+|\d+)`;
const simple = new RegExp(`^(${number})(?:\\.(\\d+))?(億円|万円|千円|円)?$`);
const compound = new RegExp(
  `^(?:(${number})億)?(?:(${number})万)?(?:(${number})千)?(?:(${number})(?:\\.(\\d+))?)?円$`
);

function parse(text: string, unit?: Unit) {
  const raw = text.replace(/^約?[+＋−－△▲-]?/, "");
  const sign = text.slice(0, text.length - raw.length);
  const single = simple.exec(raw);
  if (single) {
    const [, digits, decimals = "", suffix] = single;
    const source = (suffix || unit) as Unit | undefined;
    if (!source) return;
    const shift = shifts[source];
    // 小数点を文字列上で移動する。円未満の桁は丸めない。
    const integer = BigInt(
      digits.replaceAll(",", "") + decimals.padEnd(shift, "0").slice(0, shift)
    );
    const fraction = decimals.slice(shift).replace(/0+$/, "");
    return { sign, integer, fraction, precision: shift - decimals.length };
  }
  const parts = compound.exec(raw);
  if (!parts || !/[0-9]/.test(raw)) return;
  const [oku, man, sen, yen] = parts
    .slice(1, 5)
    .map((x) => BigInt(x?.replaceAll(",", "") || 0));
  return {
    sign,
    integer:
      oku * BigInt(100000000) + man * BigInt(10000) + sen * BigInt(1000) + yen,
    fraction: parts[5]?.replace(/0+$/, "") ?? "",
    precision: 0,
  };
}

function format({
  integer,
  fraction,
  sign,
}: NonNullable<ReturnType<typeof parse>>) {
  const group = (n: bigint) =>
    n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const base = BigInt(10000);
  const oku = integer / base / base,
    man = (integer / base) % base,
    yen = integer % base;
  const units = (oku ? `${group(oku)}億` : "") + (man ? `${group(man)}万` : "");
  const rest = yen || fraction || !units ? group(yen) : "";
  return `${sign}${units}${rest}${fraction ? `.${fraction}` : ""}円`;
}

// 原稿に既に併記がある場合は、同額または概算の表示精度内の確定値だけを採用。
function singleAmount(text: string, unit?: Unit) {
  const pair = /^([^（）]+円)（([^（）]+円)）$/.exec(text);
  if (!pair) return parse(text, unit);
  const a = parse(pair[1]),
    b = parse(pair[2]);
  if (!a || !b) return;
  const [rough, exact] = b.sign.startsWith("約") ? [b, a] : [a, b];
  if (rough.sign.replace(/^約/, "") !== exact.sign) return;
  if (rough.integer === exact.integer && rough.fraction === exact.fraction)
    return exact;
  if (
    !rough.sign.startsWith("約") ||
    rough.precision <= 0 ||
    rough.fraction ||
    exact.fraction
  )
    return;
  const delta = rough.integer - exact.integer;
  const step = BigInt(10) ** BigInt(rough.precision);
  if (delta > -step && delta < step) return exact;
}

export function amount(text: string, unit?: Unit) {
  const parts =
    /^(純利益|純損失|年)?(.+?)((?:増額|減額)(?:（[^（）円]+）)?|／平方メートル)?$/.exec(
      text
    );
  if (!parts) return;
  const value = singleAmount(parts[2], unit);
  if (value) return `${parts[1] ?? ""}${format(value)}${parts[3] ?? ""}`;
}
