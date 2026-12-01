// Markdown written by the agent, rendered for reading.
// The text can echo tool results (data from the sources), so the HTML from marked always goes
// through DOMPurify, and links open in a new tab without access to this page.
import DOMPurify from "dompurify";
import { marked } from "marked";
import { useMemo } from "react";

DOMPurify.addHook("afterSanitizeAttributes", (node) => {
  if (node.tagName === "A") { node.setAttribute("target", "_blank"); node.setAttribute("rel", "noopener noreferrer"); }
});

export function Markdown({ text }: { text: string }) {
  const html = useMemo(() => DOMPurify.sanitize(marked.parse(text, { async: false, gfm: true, breaks: false }) as string,
    { FORBID_TAGS: ["img", "style", "form", "input", "button", "iframe"] }), [text]);
  return <div className="markdown" dangerouslySetInnerHTML={{ __html: html }} />;
}
