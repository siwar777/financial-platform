/** One CSV cell. Text starting with = + - @ is neutralised so Excel never runs it as a formula. */
export function cell(value) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'number') return String(value);
  let text = String(value);
  if (/^[=+\-@\t\r]/.test(text) && !/^-?\d+(\.\d+)?$/.test(text)) text = `'${text}`;
  return /[";\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** Semicolon separated with a BOM: opens correctly in a French Excel. */
export function toCsv(columns, rows) {
  const lines = [columns, ...rows.map((row) => columns.map((c) => row[c]))];
  return '\ufeff' + lines.map((line) => line.map(cell).join(';')).join('\r\n');
}

export function download(filename, content, type = 'text/csv;charset=utf-8') {
  const url = URL.createObjectURL(content instanceof Blob ? content : new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
