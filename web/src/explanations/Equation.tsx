function fraction(text: string) {
  let depth = 0
  let divide = -1
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '(') depth++
    if (text[i] === ')') depth--
    if (depth !== 0) continue
    if ('+-−*/'.includes(text[i])) return null
    if (text[i] === '÷') divide = i
    if (divide >= 0 && text[i] === '×') {
      if (!/^× [0-9]+$/.test(text.slice(i))) return null
      return [text.slice(0, divide), text.slice(divide + 1, i), text.slice(i)]
    }
  }
  return divide < 0 ? null : [text.slice(0, divide), text.slice(divide + 1), '']
}

function Terms({ text }: { text: string }) {
  return text
    .trim()
    .split(/ ([×÷+−]) /)
    .map((part, i) =>
      i % 2 ? (
        <strong key={i} className="mx-2 text-heading text-accent">
          {' '}
          {part}{' '}
        </strong>
      ) : (
        <span key={i}>{part}</span>
      ),
    )
}

export function Equation({ text }: { text: string }) {
  const expression = text.replaceAll(' / ', ' ÷ ').replaceAll(' * ', ' × ').replaceAll(' - ', ' − ')
  const parts = fraction(expression)
  return (
    <div className="my-3 rounded-control bg-raised px-3 py-4 text-center text-control font-medium">
      <span className="sr-only">{text}</span>
      <div aria-hidden className="flex items-center justify-center gap-2">
        {parts ? (
          <>
            <span className="grid min-w-0 gap-2">
              <span className="border-b border-secondary pb-2">
                <Terms text={parts[0]} />
              </span>
              <span>
                <Terms text={parts[1]} />
              </span>
            </span>
            {parts[2] && <span className="shrink-0 text-accent">{parts[2]}</span>}
          </>
        ) : (
          <div>
            <Terms text={expression} />
          </div>
        )}
      </div>
    </div>
  )
}
