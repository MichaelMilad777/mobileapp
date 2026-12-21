export interface HealthData {
  days: { day: string; steps: number }[];
  latestWeight: { weight_kg: number; logged_at: string } | null;
}

export interface HealthService {
  /** False when the native module or the platform health store is missing (e.g. Expo Go). */
  isAvailable(): Promise<boolean>;
  /** Shows the system permission sheet. Resolves true when reading may work. */
  requestPermissions(): Promise<boolean>;
  /** Daily step totals for the last `days` days and the newest weight sample. */
  read(days: number): Promise<HealthData>;
}
