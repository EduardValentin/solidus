const placement = /^(?:hidden|block|(?:scroll-)?-?m[xytrblse]?-(?:auto|px|[\d.]+)|(?:min-|max-)?w-[\w./-]+|(?:order|basis|self|justify-self|place-self|col|row)-[\w./-]+|(?:grow|shrink)(?:-0)?|flex-(?:1|auto|initial|none))$/

function allowed(node) {
  if (!node) return false
  if (node.type === 'JSXExpressionContainer') return allowed(node.expression)
  if (node.type === 'ConditionalExpression') return allowed(node.consequent) && allowed(node.alternate)
  if (node.type !== 'Literal' || typeof node.value !== 'string') return false
  return node.value.trim().split(/\s+/).every((token) => placement.test(token.split(':').at(-1)))
}

export const placementOnly = {
  create(context) {
    const primitives = new Set()
    return {
      ImportDeclaration(node) {
        if (/(^|\/)ui(\/|$)/.test(node.source.value)) {
          for (const specifier of node.specifiers) primitives.add(specifier.local.name)
        }
      },
      'JSXAttribute[name.name="className"]'(node) {
        const tag = node.parent.name
        const local = tag.type === 'JSXMemberExpression' ? tag.object.name : tag.name
        if (primitives.has(local) && !allowed(node.value)) {
          context.report({ node, message: 'Use only placement classes on a UI component. Put its appearance in ui/.' })
        }
      },
    }
  },
}
