import { type ReactNode } from "react";

interface MarkdownViewProps {
  text: string;
}

function renderInline(line: string, keyPrefix: string): ReactNode[] {
  const parts = line.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, index) => {
    const key = `${keyPrefix}-${String(index)}`;
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }
    return <span key={key}>{part}</span>;
  });
}

function parseTable(lines: string[], startIndex: number) {
  const rows: string[][] = [];
  let index = startIndex;
  while (index < lines.length && lines[index].trim().startsWith("|")) {
    const cells = lines[index]
      .trim()
      .slice(1, -1)
      .split("|")
      .map((cell) => cell.trim());
    const isSeparator = cells.every((cell) => /^[-:]+$/.test(cell));
    if (!isSeparator) rows.push(cells);
    index += 1;
  }
  return { rows, nextIndex: index };
}

function parseList(lines: string[], startIndex: number, pattern: RegExp) {
  const items: string[] = [];
  let index = startIndex;
  while (index < lines.length && pattern.test(lines[index].trim())) {
    items.push(lines[index].trim().replace(pattern, ""));
    index += 1;
  }
  return { items, nextIndex: index };
}

export function MarkdownView({ text }: Readonly<MarkdownViewProps>) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const trimmed = lines[index].trim();
    if (!trimmed) {
      index += 1;
      continue;
    }
    const key = `md-${String(index)}`;
    if (trimmed.startsWith("# ")) {
      blocks.push(<h2 key={key}>{trimmed.slice(2)}</h2>);
      index += 1;
    } else if (trimmed.startsWith("## ")) {
      blocks.push(<h3 key={key}>{trimmed.slice(3)}</h3>);
      index += 1;
    } else if (trimmed.startsWith("|")) {
      const table = parseTable(lines, index);
      const [header, ...body] = table.rows;
      blocks.push(
        <div className="table-wrap" key={key}>
          <table className="data-table">
            <thead>
              <tr>
                {header.map((cell, ci) => (
                  <th key={`${key}-h-${String(ci)}`}>{cell}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {body.map((row, ri) => (
                <tr key={`${key}-r-${String(ri)}`}>
                  {row.map((cell, ci) => (
                    <td key={`${key}-c-${String(ri)}-${String(ci)}`}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      index = table.nextIndex;
    } else if (trimmed.startsWith("- ")) {
      const list = parseList(lines, index, /^- /);
      blocks.push(
        <ul key={key}>
          {list.items.map((item, li) => (
            <li key={`${key}-u-${String(li)}`}>
              {renderInline(item, `${key}-ui-${String(li)}`)}
            </li>
          ))}
        </ul>,
      );
      index = list.nextIndex;
    } else if (/^\d+\. /.test(trimmed)) {
      const list = parseList(lines, index, /^\d+\. /);
      blocks.push(
        <ol key={key}>
          {list.items.map((item, li) => (
            <li key={`${key}-o-${String(li)}`}>
              {renderInline(item, `${key}-oi-${String(li)}`)}
            </li>
          ))}
        </ol>,
      );
      index = list.nextIndex;
    } else {
      blocks.push(<p key={key}>{renderInline(trimmed, key)}</p>);
      index += 1;
    }
  }

  return <div className="policy-doc">{blocks}</div>;
}
