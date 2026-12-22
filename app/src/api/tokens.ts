import * as SecureStore from '../services/storage';
import type { TokenPair } from './types';

const KEY = 'auth_tokens';

let cache: TokenPair | null | undefined;

export async function getTokens(): Promise<TokenPair | null> {
  if (cache !== undefined) return cache;
  try {
    const raw = await SecureStore.getItemAsync(KEY);
    cache = raw ? (JSON.parse(raw) as TokenPair) : null;
  } catch {
    cache = null;
  }
  return cache;
}

export async function setTokens(tokens: TokenPair | null): Promise<void> {
  cache = tokens;
  if (tokens) {
    await SecureStore.setItemAsync(
      KEY,
      JSON.stringify({ access_token: tokens.access_token, refresh_token: tokens.refresh_token }),
    );
  } else {
    await SecureStore.deleteItemAsync(KEY);
  }
}
