import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import { namedPanels, refreshTemplatesAndPages, type Panel } from './panels.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type TemplateList = Schemas['TemplateListAnswer']
export type Template = Omit<Schemas['TemplateAnswer'], 'panels'> & { panels: Panel[] }
export type TemplateSummary = TemplateList['templates'][number]

const templatePath = (id: number) => `/layout-templates/${id}`
const companyPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}`

export function useLayoutTemplates() {
  return useQuery({ queryKey: ['layout-templates'], queryFn: () => request<TemplateList>('GET', '/layout-templates') })
}

export function useLayoutTemplate(id: number) {
  return useQuery({
    queryKey: ['layout-template', id],
    queryFn: () => request<Schemas['TemplateAnswer']>('GET', templatePath(id)),
    select: namedPanels,
  })
}

function useTemplateWrite<Asked, Answer>(write: (asked: Asked) => Promise<Answer>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: write,
    onSuccess: () => refreshTemplatesAndPages(client),
  })
}

export function useCreateTemplate() {
  return useTemplateWrite((template: Schemas['Body_create_layout_template_api_layout_templates_post']) =>
    request<Schemas['CreatedTemplateAnswer']>('POST', '/layout-templates', template),
  )
}

type TemplateChange = Schemas['Body_update_layout_template_api_layout_templates__id__put'] & { id: number }

export function useUpdateTemplate() {
  return useTemplateWrite(({ id, ...change }: TemplateChange) =>
    request<Schemas['TemplateAnswer']>('PUT', templatePath(id), change),
  )
}

export function useDeleteTemplate() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => request<Schemas['DeletedTemplateAnswer']>('DELETE', templatePath(id)),
    onSuccess: (_, id) => refreshTemplatesAndPages(client, id),
  })
}

export function useChooseTemplate(ticker: string) {
  return useTemplateWrite(async (templateId: number) => {
    const path = `${companyPath(ticker)}/layout-template`
    return namedPanels(await request<Schemas['LayoutAnswer']>('PUT', path, { template_id: templateId }))
  })
}

export function useSaveAsTemplate(ticker: string) {
  return useTemplateWrite((name: string) =>
    request<Schemas['SavedTemplateAnswer']>('POST', `${companyPath(ticker)}/layout/save-as-template`, { name }),
  )
}
