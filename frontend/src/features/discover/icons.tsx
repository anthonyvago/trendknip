import type { ReactNode } from 'react'

function Icon({ children, filled = false }: { children: ReactNode; filled?: boolean }) {
  return (
    <svg
      viewBox="0 0 20 20"
      aria-hidden="true"
      className="size-4 shrink-0"
      fill={filled ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {children}
    </svg>
  )
}

export const BookmarkIcon = ({ filled }: { filled: boolean }) => (
  <Icon filled={filled}>
    <path d="M5.5 3.5h9v13L10 13l-4.5 3.5z" />
  </Icon>
)

export const MoreIcon = () => (
  <Icon filled>
    <circle cx="4.5" cy="10" r="0.8" />
    <circle cx="10" cy="10" r="0.8" />
    <circle cx="15.5" cy="10" r="0.8" />
  </Icon>
)

export const ExternalIcon = () => (
  <Icon>
    <path d="M8 5H4.5v10.5H15V12M11 4.5h4.5V9M15.5 4.5 9 11" />
  </Icon>
)

export const BackIcon = () => (
  <Icon>
    <path d="M16 10H4M9 5l-5 5 5 5" />
  </Icon>
)
