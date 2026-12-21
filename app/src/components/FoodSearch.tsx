import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { contentApi } from '../api/endpoints';

/** Debounced food search shared by the food database and the food calculator. */
export function useFoodSearch() {
  const [text, setText] = useState('');
  const [q, setQ] = useState('');
  useEffect(() => {
    const timer = setTimeout(() => setQ(text.trim()), 350);
    return () => clearTimeout(timer);
  }, [text]);
  const foods = useQuery({ queryKey: ['foods', q], queryFn: () => contentApi.foods(q), placeholderData: (prev) => prev });
  return { text, setText, foods };
}
