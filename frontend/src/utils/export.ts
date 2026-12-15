import type { SearchResponsePayload } from "../types/search";

function triggerDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function slugifyQuery(query: string): string {
  const cleaned = query
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
  return cleaned || "exa-search";
}

export function exportAsJson(data: SearchResponsePayload): void {
  const filename = `${slugifyQuery(data.query)}.json`;
  triggerDownload(filename, JSON.stringify(data, null, 2) + "\n", "application/json;charset=utf-8");
}

export function exportAsMarkdown(data: SearchResponsePayload): void {
  const lines: string[] = [
    `# Search Results: ${data.query}`,
    "",
    `- **Source:** ${data.source}${data.cached_at ? ` (cached at \`${data.cached_at}\`)` : ""}`,
    `- **Search Type:** \`${data.search_type}\``,
    `- **Preset:** \`${data.preset ?? "general"}\``,
    `- **Results:** ${data.result_count}`,
    "",
  ];

  if (data.results.length === 0) {
    lines.push("_No results found._");
  } else {
    data.results.forEach((item, idx) => {
      const title = item.title || "(Untitled)";
      lines.push(item.url ? `## ${idx + 1}. [${title}](${item.url})` : `## ${idx + 1}. ${title}`);
      if (item.source) lines.push(`- **Source:** \`${item.source}\``);
      if (item.published_date) lines.push(`- **Published:** ${item.published_date}`);
      if (item.author) lines.push(`- **Author:** ${item.author}`);
      if (item.highlights.length > 0) {
        lines.push("", "### Highlights");
        for (const h of item.highlights) {
          lines.push(`- ${h}`);
        }
      }
      if (item.text) {
        lines.push("", "### Text Excerpt", "", item.text);
      }
      lines.push("");
    });
  }

  const filename = `${slugifyQuery(data.query)}.md`;
  triggerDownload(filename, lines.join("\n").trimEnd() + "\n", "text/markdown;charset=utf-8");
}
