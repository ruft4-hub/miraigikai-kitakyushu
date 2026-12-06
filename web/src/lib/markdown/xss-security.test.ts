import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { parseMarkdown } from "./index";

async function render(markdown: string) {
  return renderToStaticMarkup(
    await parseMarkdown(markdown)
  );
}

describe("議案解説のXSS防御", () => {
  it("script要素を実行可能なHTMLにしない", async () => {
    const html = await render(
      '<script>alert("test")</script>'
    );
    expect(html).not.toMatch(/<script\\b/i);
  });

  it("不正なiframeを除去する", async () => {
    const html = await render(
      '<iframe src="https://example.com"></iframe>'
    );
    expect(html).not.toMatch(/<iframe\\b/i);
  });

  it("JavaScriptリンクを許可しない", async () => {
    const html = await render(
      "[危険なリンク](javascript:alert%281%29)"
    );
    expect(html).not.toMatch(/href=["']javascript:/i);
  });

  it("画像のイベント属性を許可しない", async () => {
    const html = await render(
      '<img src="x" onerror="alert(1)">'
    );
    expect(html).not.toMatch(
      /<img[^>]*\\bonerror\\s*=/i
    );
  });

  it("正常な公式資料リンクを維持する", async () => {
    const html = await render(
      "[公式資料](https://www.city.kitakyushu.lg.jp/)"
    );

    expect(html).toContain(
      'href="https://www.city.kitakyushu.lg.jp/"'
    );
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
  });
});
