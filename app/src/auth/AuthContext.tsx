import { useQueryClient } from '@tanstack/react-query';
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { setSessionExpiredHandler } from '../api/client';
import { authApi } from '../api/endpoints';
import { pendingModalStore } from '../api/pendingModal';
import { getTokens, setTokens } from '../api/tokens';
import type { TokenPair, VerifyResponse } from '../api/types';
import { claimDevice, clearLocalUserData } from '../services/localUser';
import { getPushToken } from '../services/push';

type Status = 'loading' | 'signedIn' | 'signedOut';

interface Auth {
  status: Status;
  signIn: (result: VerifyResponse) => Promise<void>;
  signOut: () => Promise<void>;
  /** After the server deleted the account: nothing left to revoke, only local state to drop. */
  forgetAccount: () => Promise<void>;
}

/** Revokes the refresh token and unregisters this device's push token. Best effort. */
async function revoke(tokens: TokenPair | null): Promise<void> {
  if (!tokens) return;
  await authApi.logout(tokens.refresh_token, await getPushToken()).catch(() => {});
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
    setSessionExpiredHandler((expired) => {
      void revoke(expired);
      reset();
    });
    getTokens().then((t) => setStatus(t ? 'signedIn' : 'signedOut'));
  }, [reset]);

  const value = useMemo<Auth>(
    () => ({
      status,
      async signIn(result) {
        queryClient.clear();
        pendingModalStore.set(null);
        await claimDevice(result.user.id);
        await setTokens(result);
        setStatus('signedIn');
      },
      async signOut() {
        await revoke(await getTokens());
        await setTokens(null);
        await clearLocalUserData();
        reset();
      },
      async forgetAccount() {
        await setTokens(null);
        await clearLocalUserData();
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
