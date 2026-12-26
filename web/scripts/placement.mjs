const display = /^(?:hidden|block|inline|inline-block|flex|inline-flex|grid|inline-grid|contents|flow-root)$/
const position = /^(?:static|relative|absolute|fixed|sticky|-?(?:inset(?:-[xy])?|top|right|bottom|left|start|end|z)-[\w./-]+)$/
const space = /^(?:(?:scroll-)?-?m[xytrblse]?-(?:auto|px|[\d.]+)|(?:min-|max-)?w-[\w./-]+)$/
const item = /^(?:(?:order|basis|self|justify-self|place-self|col|row)-[\w./-]+|(?:grow|shrink)(?:-0)?|flex-(?:1|auto|initial|none))$/

function allowed(node) {
  if (!node) return false
  if (node.type === 'JSXExpressionContainer') return allowed(node.expression)
  if (node.type === 'ConditionalExpression') return allowed(node.consequent) && allowed(node.alternate)
  if (node.type === 'LogicalExpression' && node.operator === '&&') return allowed(node.right)
  if (node.type === 'Identifier') return node.name === 'undefined'
  if (node.type === 'TemplateLiteral' && !node.expressions.length) return allowed(node.quasis[0].value)
  const value = node.cooked ?? node.value
  return typeof value === 'string' && value.trim().split(/\s+/).every((token) =>
    [display, position, space, item].some((rule) => rule.test(token.split(':').at(-1))))
}

export const placementOnly = {
  create(context) {
    const primitives = new Set()
    return {
      ImportDeclaration(node) {
        if (/^(\.\.?\/)+ui(\/|$)/.test(node.source.value)) {
          for (const specifier of node.specifiers) primitives.add(specifier.local.name)
        }
      },
      JSXOpeningElement(node) {
        const tag = node.name
        const local = tag.type === 'JSXMemberExpression' ? tag.object.name : tag.name
        if (!primitives.has(local)) return
        for (const attribute of node.attributes) {
          const props = attribute.argument?.properties ?? [attribute]
          for (const prop of props) {
            const key = prop.name?.name ?? prop.key?.name ?? prop.key?.value
            if (key === 'className' && !allowed(prop.value)) {
              context.report({ node: prop, message: 'Use only placement classes on a UI component. Put its appearance in ui/.' })
            }
          }
        }
      },
    }
  },
}
