import { createContext, useContext } from 'react'
import { type PanelSession } from '@/stores/auth-store'

const PanelSessionContext = createContext<PanelSession | null>(null)

export function PanelSessionProvider({
  session,
  children,
}: {
  session: PanelSession
  children: React.ReactNode
}) {
  return (
    <PanelSessionContext.Provider value={session}>
      {children}
    </PanelSessionContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePanelSession() {
  const session = useContext(PanelSessionContext)
  if (!session) {
    throw new Error('usePanelSession must be used within PanelSessionProvider')
  }
  return session
}
