/** The profile's `diseases` field is a plain string on the server; this maps it to the form's choices. */
export const DISEASE_NAMES = ['ضغط', 'سكر', 'قلب', 'مناعة'] as const;
export const NO_DISEASES = 'لا يوجد';
export const OTHER = 'أخرى';
export const OTHER_MAX = 500;

export type DiseaseChoice = (typeof DISEASE_NAMES)[number] | typeof OTHER | typeof NO_DISEASES;

export const DISEASE_OPTIONS: { value: DiseaseChoice; label: string }[] = [
  { value: NO_DISEASES, label: 'معنديش أمراض' },
  { value: 'ضغط', label: 'ضغط' },
  { value: 'قلب', label: 'قلب' },
  { value: 'سكر', label: 'سكر' },
  { value: 'مناعة', label: 'مناعة' },
  { value: OTHER, label: OTHER },
];

/** «معنديش أمراض» is exclusive: picking it clears the rest, and picking anything else clears it. */
export function toggleDisease(selected: DiseaseChoice[], choice: DiseaseChoice): DiseaseChoice[] {
  if (selected.includes(choice)) return selected.filter((c) => c !== choice);
  if (choice === NO_DISEASES) return [NO_DISEASES];
  return [...selected.filter((c) => c !== NO_DISEASES), choice];
}

export function serializeDiseases(selected: DiseaseChoice[], otherText: string): string {
  if (selected.includes(NO_DISEASES)) return NO_DISEASES;
  const parts: string[] = DISEASE_OPTIONS.map((o) => o.value).filter((v) => v !== OTHER && selected.includes(v));
  if (selected.includes(OTHER)) parts.push(`${OTHER}: ${otherText.trim()}`);
  return parts.join('، ');
}

/** Anything that is not one of the known names is kept as «أخرى» text, so old free text is not lost. */
export function parseDiseases(stored: string): { selected: DiseaseChoice[]; otherText: string } {
  let known = stored.trim();
  if (known === NO_DISEASES) return { selected: [NO_DISEASES], otherText: '' };

  // Everything after «أخرى:» is the user's own text, commas included.
  let described = '';
  const marker = /(^|،)\s*أخرى\s*:/.exec(known);
  if (marker) {
    described = known.slice(marker.index + marker[0].length).trim();
    known = known.slice(0, marker.index);
  }

  const selected: DiseaseChoice[] = [];
  const leftover: string[] = [];
  let other = Boolean(marker);
  for (const part of known.split('،').map((p) => p.trim()).filter(Boolean)) {
    const name = DISEASE_NAMES.find((n) => n === part);
    if (name) {
      if (!selected.includes(name)) selected.push(name);
    } else {
      other = true;
      if (part !== OTHER) leftover.push(part);
    }
  }
  if (other) selected.push(OTHER);
  return { selected, otherText: [...leftover, described].filter(Boolean).join('، ') };
}
