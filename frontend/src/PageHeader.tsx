interface PageHeaderProps {
  /** Small uppercase label above the title, e.g. "Workspace 01 · M01 + M02". */
  code: string
  title: string
  description: string
}

/** Shared page header so every workspace starts with the same title block. */
export function PageHeader({ code, title, description }: PageHeaderProps) {
  return (
    <header className="page-header">
      <p className="eyebrow">{code}</p>
      <h1>{title}</h1>
      <p className="page-description">{description}</p>
    </header>
  )
}
