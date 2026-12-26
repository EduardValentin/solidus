type Figure = { source: string; name: string }

/** Names a row by the figure it stands for, as `rowMarkers` and `rowActions` are keyed. */
export const rowKey = ({ source, name }: Figure) => `${source}:${name}`
