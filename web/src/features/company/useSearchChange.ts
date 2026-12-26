import { useLocation, useNavigate } from 'react-router'

/** Changes the query of the address in place and keeps its fragment, which React Router's own setter drops. */
export function useSearchChange() {
  const { search, hash } = useLocation()
  const navigate = useNavigate()

  return (change: (params: URLSearchParams) => void) => {
    const params = new URLSearchParams(search)
    change(params)
    navigate({ search: params.toString(), hash }, { replace: true })
  }
}
