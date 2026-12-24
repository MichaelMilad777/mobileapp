import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';

import { profileApi } from '../api/endpoints';
import { keys, useMe } from '../api/hooks';
import type { Gender, MaritalStatus, Profile } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { LegalLinks } from '../components/LegalLinks';
import { SearchablePicker } from '../components/SearchablePicker';
import { Button, Card, Checkbox, Chips, ErrorText, Input, MultiChips, QueryState, Screen, Txt } from '../components/ui';
import { DISEASE_OPTIONS, OTHER, OTHER_MAX, parseDiseases, serializeDiseases, toggleDisease } from '../utils/diseases';
import { inRange, parseNumber } from '../utils/format';

export default function ProfileWizard() {
  const me = useMe();
  if (!me.data) {
    return (
      <Screen>
        <QueryState query={me} />
      </Screen>
    );
  }
  return <Wizard initial={me.data.profile} />;
}

const STEPS = ['بياناتك الأساسية', 'الحالة الصحية', 'العنوان والموافقة'];

const yesNo = [
  { value: false, label: 'لا' },
  { value: true, label: 'أيوه' },
];

function Wizard({ initial }: { initial: Profile | null }) {
  const queryClient = useQueryClient();
  const { signOut } = useAuth();
  const [step, setStep] = useState(0);

  const [age, setAge] = useState(initial ? String(initial.age) : '');
  const [gender, setGender] = useState<Gender | null>(initial?.gender ?? null);
  const [weight, setWeight] = useState(initial ? String(initial.weight_kg) : '');
  const [height, setHeight] = useState(initial ? String(initial.height_cm) : '');
  const [marital, setMarital] = useState<MaritalStatus | null>(initial?.marital_status ?? null);
  const [pregnant, setPregnant] = useState(initial?.pregnant ?? false);
  const [pregnancyMonth, setPregnancyMonth] = useState<number | null>(initial?.pregnancy_month ?? null);
  const [breastfeeding, setBreastfeeding] = useState(initial?.breastfeeding ?? false);
  const [breastfeedingMonths, setBreastfeedingMonths] = useState(
    initial?.breastfeeding_months != null ? String(initial.breastfeeding_months) : '',
  );
  const [savedDiseases] = useState(() => parseDiseases(initial?.diseases ?? ''));
  const [diseases, setDiseases] = useState(savedDiseases.selected);
  const [otherDisease, setOtherDisease] = useState(savedDiseases.otherText);
  const [medications, setMedications] = useState(initial?.daily_medications ?? '');
  const [governorate, setGovernorate] = useState<number | null>(initial?.governorate_id ?? null);
  const [area, setArea] = useState<number | null>(initial?.area_id ?? null);
  const [address, setAddress] = useState(initial?.address ?? '');
  const [consent, setConsent] = useState(Boolean(initial?.health_consent_at));

  const governorates = useQuery({ queryKey: ['governorates'], queryFn: profileApi.governorates, staleTime: 3600_000 });
  const areas = useQuery({
    queryKey: ['areas', governorate],
    queryFn: () => profileApi.areas(governorate!),
    enabled: governorate !== null,
    staleTime: 3600_000,
  });

  const ageN = parseNumber(age);
  const weightN = parseNumber(weight);
  const heightN = parseNumber(height);
  const monthsN = parseNumber(breastfeedingMonths);
  const female = gender === 'female';
  const hasOtherDisease = diseases.includes(OTHER);
  const diseasesValid = diseases.length > 0 && (!hasOtherDisease || otherDisease.trim().length > 0);

  const stepValid = [
    inRange(ageN, 18, 100) && Number.isInteger(ageN) && gender !== null && inRange(weightN, 30, 350) && inRange(heightN, 100, 230) && marital !== null,
    diseasesValid &&
      (!female || ((!pregnant || pregnancyMonth !== null) && (!breastfeeding || (inRange(monthsN, 0, 48) && Number.isInteger(monthsN))))),
    governorate !== null && area !== null && address.trim().length >= 5 && consent,
  ][step];

  const save = useMutation({
    mutationFn: () =>
      profileApi.save({
        age: ageN!,
        gender: gender!,
        weight_kg: weightN!,
        height_cm: heightN!,
        marital_status: marital!,
        pregnant: female && pregnant,
        pregnancy_month: female && pregnant ? pregnancyMonth : null,
        breastfeeding: female && breastfeeding,
        breastfeeding_months: female && breastfeeding ? monthsN : null,
        diseases: serializeDiseases(diseases, otherDisease),
        daily_medications: medications.trim(),
        governorate_id: governorate!,
        area_id: area!,
        address: address.trim(),
        health_consent: consent,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: keys.me });
      void queryClient.invalidateQueries({ queryKey: keys.summary });
      void queryClient.invalidateQueries({ queryKey: keys.history });
      if (router.canGoBack()) router.back();
      else router.replace('/');
    },
  });

  return (
    <Screen>
      <Txt variant="small">
        خطوة {step + 1} من {STEPS.length}
      </Txt>
      <Txt variant="title">{STEPS[step]}</Txt>
      <Card>
        <Txt>البيانات دي مهمة جداً لتحديد الخدمة المناسبة</Txt>
      </Card>

      {step === 0 ? (
        <>
          <Input label="السن (18 سنة أو أكتر)" value={age} onChangeText={setAge} keyboardType="number-pad" maxLength={3} />
          <Chips
            label="النوع"
            value={gender}
            onChange={setGender}
            options={[
              { value: 'female', label: 'أنثى' },
              { value: 'male', label: 'ذكر' },
            ]}
          />
          <Input label="الوزن (كيلو)" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" maxLength={6} />
          <Input label="الطول (سم)" value={height} onChangeText={setHeight} keyboardType="decimal-pad" maxLength={6} />
          <Chips
            label="الحالة الاجتماعية"
            value={marital}
            onChange={setMarital}
            options={[
              { value: 'single', label: female ? 'عزباء' : 'أعزب' },
              { value: 'married', label: female ? 'متزوجة' : 'متزوج' },
              { value: 'divorced', label: female ? 'مطلقة' : 'مطلق' },
              { value: 'widowed', label: female ? 'أرملة' : 'أرمل' },
            ]}
          />
        </>
      ) : null}

      {step === 1 ? (
        <>
          {female ? (
            <>
              <Chips label="هل في حمل؟" value={pregnant} onChange={setPregnant} options={yesNo} />
              {pregnant ? (
                <Chips
                  label="في الشهر الكام؟"
                  value={pregnancyMonth}
                  onChange={setPregnancyMonth}
                  options={[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => ({ value: n, label: String(n) }))}
                />
              ) : null}
              <Chips label="هل في رضاعة؟" value={breastfeeding} onChange={setBreastfeeding} options={yesNo} />
              {breastfeeding ? (
                <Input label="مدة الرضاعة لحد دلوقتي (بالشهور)" value={breastfeedingMonths} onChangeText={setBreastfeedingMonths} keyboardType="number-pad" maxLength={2} />
              ) : null}
            </>
          ) : null}
          <MultiChips
            label="أمراض أو مشاكل صحية (ممكن تختار أكتر من واحد)"
            options={DISEASE_OPTIONS}
            selected={diseases}
            onToggle={(choice) => setDiseases(toggleDisease(diseases, choice))}
          />
          {hasOtherDisease ? (
            <Input
              label="اكتب المرض أو المشكلة الصحية"
              value={otherDisease}
              onChangeText={setOtherDisease}
              multiline
              // Older free-text answers can be longer than the limit; don't cut them.
              maxLength={Math.max(OTHER_MAX, savedDiseases.otherText.length)}
            />
          ) : null}
          <Input label="أدوية بتاخدها يومياً (سيبها فاضية لو مفيش)" value={medications} onChangeText={setMedications} multiline maxLength={1000} />
        </>
      ) : null}

      {step === 2 ? (
        <>
          <ErrorText error={governorates.error ?? areas.error} />
          {governorates.error ? <Button title="جرّب تاني" kind="secondary" onPress={() => void governorates.refetch()} /> : null}
          <SearchablePicker
            label="المحافظة"
            placeholder="اختار المحافظة"
            options={governorates.data ?? []}
            loading={governorates.isLoading}
            value={governorate}
            onChange={(id) => {
              setGovernorate(id);
              if (id !== governorate) setArea(null);
            }}
          />
          <SearchablePicker
            label="المنطقة"
            placeholder="اختار المنطقة"
            options={areas.data ?? []}
            loading={areas.isLoading}
            value={area}
            onChange={setArea}
            disabled={governorate === null}
          />
          <Input label="العنوان بالتفصيل" value={address} onChangeText={setAddress} multiline maxLength={500} />
          <Checkbox checked={consent} onChange={setConsent} label="أوافق على حفظ بياناتي الصحية واستخدامها لتحديد الخدمة المناسبة ليا." />
          <LegalLinks />
        </>
      ) : null}

      <ErrorText error={save.error} />
      {step < STEPS.length - 1 ? (
        <Button title="التالي" onPress={() => setStep(step + 1)} disabled={!stepValid} />
      ) : (
        <Button title="حفظ" onPress={() => save.mutate()} disabled={!stepValid} loading={save.isPending} />
      )}
      {step > 0 ? <Button title="السابق" kind="secondary" onPress={() => setStep(step - 1)} /> : null}
      {!initial && step === 0 ? (
        <>
          <Button title="تسجيل خروج" kind="plain" onPress={() => void signOut()} />
          {/* The tabs (and حسابي) are not reachable before the first save. */}
          <Button title="حذف الحساب" kind="plain" onPress={() => router.push('/delete-account')} />
        </>
      ) : null}
    </Screen>
  );
}
