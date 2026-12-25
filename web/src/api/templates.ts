import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import { namedPanels, type Panel } from './panels.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type TemplateList = Schemas['TemplateListAnswer']
export type Template = Omit<Schemas['TemplateAnswer'], 'panels'> & { panels: Panel[] }
export type TemplateSummary = TemplateList['templates'][number]

const TEMPLATES = ['layout-templates']
const templatePath = (id: number) => `/layout-templates/${id}`
const companyPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}`

export function useLayoutTemplates() {
  return useQuery({ queryKey: TEMPLATES, queryFn: () => request<TemplateList>('GET', '/layout-templates') })
}

export function useLayoutTemplate(id: number) {
  return useQuery({
    queryKey: ['layout-template', id],
    queryFn: () => request<Schemas['TemplateAnswer']>('GET', templatePath(id)),
    select: namedPanels,
  })
}

/** A write to a template can change the list, any template and the page of any company. */
function useTemplateWrite<Asked, Answer>(write: (asked: Asked) => Promise<Answer>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: write,
    onSuccess: () =>
      Promise.all(
        [TEMPLATES, ['layout-template'], ['layout']].map((queryKey) => client.invalidateQueries({ queryKey })),
      ),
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
  return useTemplateWrite((id: number) => request<Schemas['DeletedTemplateAnswer']>('DELETE', templatePath(id)))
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
