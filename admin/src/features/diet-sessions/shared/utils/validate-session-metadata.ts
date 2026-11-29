export function validateSessionMetadata(input: {
  session_type: unknown;
  source_url: unknown;
  is_sample: unknown;
}): string | null {
  if (
    input.session_type !== null &&
    input.session_type !== "regular" &&
    input.session_type !== "extraordinary"
  ) {
    return "会期区分が不正です";
  }

  if (typeof input.is_sample !== "boolean") {
    return "サンプル判定が不正です";
  }

  if (input.source_url !== null && typeof input.source_url !== "string") {
    return "公式情報源URLが不正です";
  }

  const sourceUrl = input.source_url?.trim() || null;

  if (sourceUrl) {
    try {
      const url = new URL(sourceUrl);
      if (
        !(
          sourceUrl.toLowerCase().startsWith("http://") ||
          sourceUrl.toLowerCase().startsWith("https://")
        ) ||
        !["http:", "https:"].includes(url.protocol) ||
        !url.hostname ||
        url.username ||
        url.password
      )
        return "公式情報源URLはHTTPまたはHTTPS形式で入力してください";
    } catch {
      return "公式情報源URLが不正です";
    }
  }

  if (!input.is_sample && input.session_type === null) {
    return "実データには会期区分が必要です";
  }

  if (!input.is_sample && !sourceUrl) {
    return "実データには公式情報源URLが必要です";
  }

  return null;
}
