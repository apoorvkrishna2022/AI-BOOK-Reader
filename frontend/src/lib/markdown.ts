// Markdown rendering configuration.
// Used by MessageBubble for assistant message rendering (react-markdown).

export const MARKDOWN_ALLOWED_ELEMENTS = [
  'p', 'strong', 'em', 'code', 'pre',
  'ul', 'ol', 'li',
  'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'blockquote', 'br', 'hr',
  'table', 'thead', 'tbody', 'tr', 'th', 'td',
  'a', 'del', 'input',
  // KaTeX-generated elements
  'span', 'div', 'svg', 'math', 'annotation',
  'semantics', 'mrow', 'mi', 'mo', 'mn', 'msup', 'msub',
  'mfrac', 'msqrt', 'mover', 'munder', 'mspace',
];
