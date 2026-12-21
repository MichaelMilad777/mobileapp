import type { PendingModal } from './types';

// GET /me returns `pending_modal` only once, so whichever request receives it must keep it
// until the user dismisses the modal.
let value: PendingModal | null = null;
const listeners = new Set<() => void>();

export const pendingModalStore = {
  get: (): PendingModal | null => value,
  set(next: PendingModal | null): void {
    value = next;
    listeners.forEach((l) => l());
  },
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};
