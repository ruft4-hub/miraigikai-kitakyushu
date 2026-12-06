import type { Element, Root } from "hast";
import { visit } from "unist-util-visit";

/**
 * YouTube URLからビデオIDを抽出する
 */
function extractYouTubeId(url: string): string | null {
  try {
    const parsed = new URL(url);

    if (
      parsed.protocol !== "https:" ||
      parsed.username ||
      parsed.password ||
      parsed.port
    ) {
      return null;
    }

    const host = parsed.hostname;
    let id: string | null = null;

    if (host === "youtu.be") {
      id = parsed.pathname.slice(1);
    } else if (
      ["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)
    ) {
      if (parsed.pathname === "/watch") {
        id = parsed.searchParams.get("v");
      } else if (parsed.pathname.startsWith("/embed/")) {
        id = parsed.pathname.slice("/embed/".length);
      }
    }

    return id && /^[A-Za-z0-9_-]{11}$/.test(id)
      ? id
      : null;
  } catch {
    return null;
  }
}

/**
 * YouTube URLをiframeに変換するrehypeプラグイン
 */
export function rehypeEmbedYouTube() {
  return (tree: Root) => {
    visit(tree, "element", (node: Element, index, parent) => {
      if (node.tagName === "p" && parent && typeof index === "number") {
        // p要素の中のテキストノードをチェック
        for (const child of node.children) {
          const text =
            child.type === "text"
              ? child.value
              : node.children.length === 1 &&
                  child.type === "element" &&
                  child.tagName === "a" &&
                  child.children.length === 1 &&
                  child.children[0].type === "text" &&
                  child.children[0].value === child.properties.href
                ? child.children[0].value
                : null;

          if (text !== null) {
            const lines = text.split("\n");

            for (const line of lines) {
              const trimmedLine = line.trim();
              if (trimmedLine.startsWith("https://")) {
                const youtubeId = extractYouTubeId(trimmedLine);
                if (youtubeId) {
                  // YouTube URLを見つけた場合、iframe要素に置き換え
                  const iframe: Element = {
                    type: "element",
                    tagName: "iframe",
                    properties: {
                      src: `https://www.youtube.com/embed/${youtubeId}`,
                      frameborder: "0",
                      allow:
                        "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture",
                      allowfullscreen: true,
                      className: ["youtube-embed"],
                    },
                    children: [],
                  };

                  // p要素をiframe要素に置き換え
                  parent.children[index] = iframe;
                  return;
                }
              }
            }
          }
        }
      }
    });
  };
}
