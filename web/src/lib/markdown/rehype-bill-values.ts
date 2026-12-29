import type { Element, ElementContent, Root, Text } from "hast";
import { amount, type Unit } from "./amount";

function plain(e?: Element) {
  const child = e?.children[0];
  return e?.children.length === 1 && child?.type === "text"
    ? child.value.trim()
    : "";
}
const txt = (value: string): Text => ({ type: "text", value });
function span(className: string, ...children: ElementContent[]): Element {
  return {
    type: "element",
    tagName: "span",
    properties: { className },
    children,
  };
}
function money(value: string) {
  // まとまりの境界だけで自然に折り返せるようにする。
  const pieces = value.split(/(?<=[億万])(?=\d)/);
  return span(
    "bill-amount",
    ...pieces.map((piece) => span("bill-group", txt(piece)))
  );
}
function dateValue(s: string) {
  const m = /^(\d{4})年(（令和\d+年）)?(\d{1,2})月(\d{1,2})日$/.exec(s);
  if (!m) return;
  const iso = [m[1], m[3].padStart(2, "0"), m[4].padStart(2, "0")].join("-");
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime()) || d.toISOString().slice(0, 10) !== iso)
    return;
  return span("bill-calendar", txt(iso.replaceAll("-", "/")), txt(m[2] ?? ""));
}
function calendar(s: string) {
  const parts = /^(.+?日)(?:～|〜|から)(.+?日)(?:まで)?(（\d+年間）)?$/.exec(s);
  if (!parts) {
    const one = dateValue(s);
    return one ? [one] : undefined;
  }
  const start = dateValue(parts[1]),
    end = dateValue(parts[2]);
  if (!start || !end) return;
  const arrow = span("bill-arrow", txt(" 〜 "));
  arrow.properties.ariaHidden = true;
  return [
    start,
    arrow,
    span("sr-only", txt("から")),
    end,
    span("sr-only", txt("まで")),
    txt(parts[3] ?? ""),
  ];
}
function elements(e: Element) {
  return e.children.filter((x): x is Element => x.type === "element");
}
function decorateTable(table: Element, unit?: Unit) {
  const head = elements(table).find((e) => e.tagName === "thead");
  const row = head && elements(head)[0];
  const headings = row ? elements(row) : [];
  const headers = headings.map(plain);
  const changed = new Set<number>();
  let converted = false;
  for (const body of elements(table).filter((e) => e.tagName === "tbody")) {
    for (const tr of elements(body)) {
      elements(tr).forEach((cell, i) => {
        const raw = plain(cell);
        if (!raw) return;
        const header = headers[i] ?? "";
        const column = /[（(](千円|万円|億円|円)[）)]$/.exec(header)?.[1] as
          | Unit
          | undefined;
        const inherited =
          /^(補正前|補正後|補正額|金額|増減額|決算額|補正[前後]限度額)$/.test(
            header
          )
            ? unit
            : undefined;
        const value = amount(raw, column ?? inherited);
        if (value) {
          cell.properties.className = "bill-money";
          if (column) changed.add(i);
          if (inherited && !column) converted = true;
          cell.children = [money(value)];
        } else {
          const dates = calendar(raw);
          if (dates) cell.children = dates;
        }
      });
    }
  }
  for (const i of changed) {
    const heading = headings[i];
    const suffix = /[（(](千円|万円|億円|円)[）)]$/;
    const label = headers[i].replace(suffix, "");
    // 原資料の単位を現在の表示単位として誤読させない。
    heading.children = [txt(label || "金額")];
    heading.properties.className = "bill-money";
  }
  // 狭い画面で金額列の対応を追えるよう、表示用見出しをセルに付ける。
  if (
    headers.length >= 3 &&
    headers.every(Boolean) &&
    elements(table).some((body) =>
      elements(body).some((tr) =>
        elements(tr).some((cell) => cell.properties.className === "bill-money")
      )
    )
  ) {
    table.properties.className = "bill-wide-money";
    table.properties.role = "table";
    for (const section of elements(table)) {
      section.properties.role = "rowgroup";
      for (const tr of elements(section)) {
        tr.properties.role = "row";
        elements(tr).forEach((cell, i) => {
          cell.properties.role =
            cell.tagName === "th" ? "columnheader" : "cell";
          if (cell.tagName === "td" && headings[i])
            cell.properties.dataHeading = plain(headings[i]);
        });
      }
    }
  }
  return converted;
}
export function rehypeBillValues() {
  return (root: Root) => {
    function visit(parent: Root | Element) {
      let unit: Unit | undefined;
      let declaration: Element | undefined;
      for (const [index, e] of parent.children.entries()) {
        if (e.type !== "element") continue;
        if (e.tagName === "table") {
          if (decorateTable(e, unit) && declaration) {
            declaration.children = [
              txt(
                plain(declaration).replace(
                  /単位([：:]\s*(?:千円|万円|億円|円)[）)]。?)$/,
                  "換算前の単位$1"
                )
              ),
            ];
            declaration = undefined;
          }
          parent.children[index] = {
            type: "element",
            tagName: "div",
            properties: {
              className: "bill-table",
              tabIndex: 0,
              role: "region",
              ariaLabel: "解説の表",
            },
            children: [e],
          };
          continue;
        }
        declaration = e;
        unit = /[（(]単位[：:]\s*(千円|万円|億円|円)[）)]。?$/.exec(
          plain(e)
        )?.[1] as Unit | undefined;
        if (e.tagName === "li") {
          const parts = /^([^：。]{1,30}：)(.+)$/.exec(plain(e));
          const value = parts && amount(parts[2]);
          if (parts && value)
            e.children = [
              span(
                "bill-item",
                span("bill-label", txt(parts[1])),
                span("bill-money", money(value))
              ),
            ];
        }
        if (["section", "ul", "ol"].includes(e.tagName)) visit(e);
      }
    }
    visit(root);
  };
}
