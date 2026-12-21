import { useQueryClient } from '@tanstack/react-query';
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { setSessionExpiredHandler } from '../api/client';
import { authApi } from '../api/endpoints';
import { pendingModalStore } from '../api/pendingModal';
import { getTokens, setTokens } from '../api/tokens';
import type { TokenPair } from '../api/types';
import { disconnectHealth } from '../services/health';

type Status = 'loading' | 'signedIn' | 'signedOut';

interface Auth {
  status: Status;
  signIn: (tokens: TokenPair) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>('loading');
  const queryClient = useQueryClient();

  const reset = useCallback(() => {
    queryClient.clear();
    pendingModalStore.set(null);
    setStatus('signedOut');
  }, [queryClient]);

  useEffect(() => {
    setSessionExpiredHandler(reset);
    getTokens().then((t) => setStatus(t ? 'signedIn' : 'signedOut'));
  }, [reset]);

  const value = useMemo<Auth>(
    () => ({
      status,
      async signIn(tokens) {
        queryClient.clear();
        await setTokens(tokens);
        setStatus('signedIn');
      },
      async signOut() {
        const tokens = await getTokens();
        if (tokens) await authApi.logout(tokens.refresh_token).catch(() => {});
        await setTokens(null);
        // The next account on this device must opt in to health sync itself.
        await disconnectHealth().catch(() => {});
        reset();
      },
    }),
    [status, queryClient, reset],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  const value = useContext(AuthContext);
  if (!value) throw new Error('AuthProvider is missing');
  return value;
}
