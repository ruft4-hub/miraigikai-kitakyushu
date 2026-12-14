import type { Root } from "hast";
import { describe, expect, it } from "vitest";
import { rehypeEmbedYouTube } from "./rehype-embed-youtube";

function transform(url: string, autoLink = false) {
  const tree: Root = {
    type: "root",
    children: [
      {
        type: "element",
        tagName: "p",
        properties: {},
        children: [
          autoLink
            ? {
                type: "element",
                tagName: "a",
                properties: { href: url },
                children: [{ type: "text", value: url }],
              }
            : { type: "text", value: url },
        ],
      },
    ],
  };

  rehypeEmbedYouTube()(tree);

  return tree.children[0];
}

describe("YouTube埋め込みの安全性", () => {
  const id = "safe123ABCD";

  it.each([
    `https://www.youtube.com/watch?v=${id}`,
    `https://youtu.be/${id}`,
    `https://youtube.com/embed/${id}`,
    `https://m.youtube.com/watch?v=${id}`,
  ])("正常なURLを許可する: %s", (url) => {
    for (const autoLink of [false, true]) {
      expect(transform(url, autoLink)).toMatchObject({
        tagName: "iframe",
        properties: {
          src: `https://www.youtube.com/embed/${id}`,
        },
      });
    }
  });

  it.each([
    `https://example.com/youtube.com/watch?v=${id}`,
    `https://notyoutube.com/watch?v=${id}`,
    `https://youtube.com.example.com/watch?v=${id}`,
    `https://youtube.com@example.com/watch?v=${id}`,
    `https://example.com/?url=youtu.be/${id}`,
    `https://www.youtube.com/watch?v=invalid`,
    `https://youtu.be/${id}/extra`,
    `https://www.youtube.com:8443/watch?v=${id}`,
    `https://www.youtube.com/watch?v=${id}%22`,
    `http://www.youtube.com/watch?v=${id}`,
  ])("不正なURLを埋め込まない: %s", (url) => {
    for (const autoLink of [false, true]) {
      expect(transform(url, autoLink)).toMatchObject({
        tagName: "p",
      });
    }
  });
});
