import React from "react";

const INLINE = /(\*\*[^*]+\*\*|`[^`]+`)/g;

function inline(text, keyPrefix) {
  return String(text)
    .split(INLINE)
    .filter(Boolean)
    .map((part, index) => {
      const key = `${keyPrefix}-${index}`;
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={key}>{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code key={key} className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.85em] text-slate-800">
            {part.slice(1, -1)}
          </code>
        );
      }
      return <React.Fragment key={key}>{part}</React.Fragment>;
    });
}

export default function MarkdownText({ text }) {
  const lines = String(text || "").split(/\r?\n/);
  const blocks = [];
  let list = [];
  let ordered = false;

  function flushList() {
    if (!list.length) return;
    const Tag = ordered ? "ol" : "ul";
    blocks.push(
      <Tag key={`list-${blocks.length}`} className={`${ordered ? "list-decimal" : "list-disc"} space-y-1 pl-5 text-sm`}>
        {list.map((item, index) => (
          <li key={`${item}-${index}`}>{inline(item, `li-${blocks.length}-${index}`)}</li>
        ))}
      </Tag>
    );
    list = [];
  }

  lines.forEach((raw, index) => {
    const line = raw.trimEnd();
    if (!line.trim()) {
      flushList();
      return;
    }
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (bullet || numbered) {
      if (numbered) ordered = true;
      else if (ordered && list.length) flushList();
      list.push((bullet || numbered)[1]);
      return;
    }
    flushList();
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      const level = Math.min(4, heading[1].length);
      const sizes = { 1: "text-lg", 2: "text-base", 3: "text-sm", 4: "text-xs" };
      blocks.push(
        <p key={`h-${index}`} className={`${sizes[level]} font-bold text-slate-900`}>
          {inline(heading[2], `h-${index}`)}
        </p>
      );
      return;
    }
    blocks.push(
      <p key={`p-${index}`} className="whitespace-pre-wrap text-sm leading-relaxed">
        {inline(line, `p-${index}`)}
      </p>
    );
  });
  flushList();
  return <div className="space-y-2">{blocks}</div>;
}
