export function basePath(): string {
  return new URL(document.baseURI).pathname.replace(/\/$/, '')
}

export function apiUrl(path: string): string {
  return `${basePath()}/api${path}`
}
