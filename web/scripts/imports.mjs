import { posix, relative, resolve, sep } from 'node:path'

const layers = {
  app: ['pages', 'features', 'panels', 'explanations', 'api', 'ui'],
  pages: ['features', 'panels', 'explanations', 'api', 'ui'],
  features: ['panels', 'explanations', 'api', 'ui'],
  panels: ['explanations', 'api', 'ui'],
  explanations: ['api', 'ui'],
  api: ['ui/format'],
  ui: [],
}

function allowed(from, name) {
  const [layer, folder] = from.split('/')
  if (/^(@base-ui\/react|class-variance-authority)(\/|$)/.test(name)) return layer === 'ui'
  if (/^recharts(\/|$)/.test(name)) return layer === 'panels' && folder === 'chart'
  if (!name.startsWith('.')) return true

  const path = posix.join(posix.dirname(from), name).replace(/\.tsx?$/, '')
  const [target, part] = path.split('/')
  if (path === 'ui/useMediaQuery') return layer === 'ui'
  if (path === 'testing' || (layer !== 'ui' && from.includes('.test.') && path.endsWith('/testing'))) return true
  if (layer === 'panels' && target === 'panels' && !folder.includes('.') && !['chart', 'frame'].includes(folder)) {
    return folder === part || ['chart', 'frame', 'registry', 'testing'].includes(part)
  }
  return layer === target || !layers[layer] || layers[layer].includes(target) || layers[layer].includes(path)
}

export const imports = {
  create(context) {
    const from = relative(resolve(context.cwd, 'src'), context.filename).split(sep).join('/')
    function check({ source }) {
      if (!source) return
      const name = source.type === 'TemplateLiteral' && !source.expressions.length
        ? source.quasis[0].value.cooked
        : source.value
      if (!name || !allowed(from, name)) {
        context.report({ node: source, message: `${from} cannot import ${name ?? 'a computed path'} here.` })
      }
    }
    return { ImportDeclaration: check, ImportExpression: check, ExportNamedDeclaration: check, ExportAllDeclaration: check }
  },
}
