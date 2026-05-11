import { Component, EventEmitter, Input, Output, OnInit, inject, PLATFORM_ID, HostListener } from '@angular/core';
import { CommonModule, isPlatformBrowser } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { CarSearchInput } from '../../models/search-input.model';
import { CarService } from '../../services/car.service';
import { environment } from '../../../environments/environment';
import { BodyType, Make, MakeResponse, Model, Year } from '../../models/car-data.model';
import { MatIconModule } from '@angular/material/icon';
import { CountryCode, Role, UICountry } from '../../models/types';
import { CITIES_BY_COUNTRIES, GCC_COUNTRIES } from '../../models/gcc-locations';

@Component({
  selector: 'app-car-wizard',
  standalone: true,
  imports: [CommonModule, FormsModule, ReactiveFormsModule, MatButtonModule, MatSnackBarModule, MatIconModule],
  templateUrl: './car-wizard.component.html',
  styleUrls: ['./car-wizard.component.scss']
})
export class CarWizardComponent {
  private readonly draftStorageKey = 'wizard_draft_v1';
  private suppressHistoryPush = false;
  @Input() enabled = true;

  @Input() bodyIcons: Record<string, string> = {};
  @Input() bodyCounts: Record<string, number> = {};
  @Input() types: string[] = [];
  @Input() availableModels: string[] = [];

  @Output() carsSelected = new EventEmitter<CarSearchInput>();

  private _snackBar = inject(MatSnackBar);
  private _carService = inject(CarService);
  private _platformId = inject(PLATFORM_ID);
  private lastCtxKey = '';

  readonly Math = Math;

  stepNums = [1, 2, 3, 4, 5, 6, 7, 8];
  currentStep = 1;
  maxUnlocked = 1;
  pageSize = 12;
  makePage = 1;

  role: Role | null = null;
  countryConfirmed = false;
  selectedCountryCode: CountryCode | null = null;
  category: 'cars' | null = null;
  yearOptions: (string | number)[] = [2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018, 2017, 2016, 2015, 2014, 2013, 2012, 2011, 2010, 'Older'];
  bodyTypesApi: BodyType[] = [];
  bodyCountsApi: Record<string, number> = {};
  typesApi: string[] = [];
  modelsTypeApi: Model[] = [];
  modelsCountApi: Record<string, number> = {};
  yearsTypeApi: Year[] = [];
  yearsCountApi: Record<string, number> = {};
  gccCountries = GCC_COUNTRIES;
  citiesByCountry = CITIES_BY_COUNTRIES;

  make: MakeResponse | undefined;
  makesLoaded = false;

  photoUrl = environment.photoUrl;
  selectedCities: string[] = [];

  stepMake: FormGroup;
  stepTypes: FormGroup;
  stepModels: FormGroup;
  stepYears: FormGroup;

  msgLocked = 'Please complete previous steps.';
  msgStep3 = 'Choose your city';
  msgStep4 = 'Browse Categories';
  msgStep5 = 'Car Make';
  msgStep6 = () => 'Body types';
  msgStep7 = () => 'Choose models';
  msgStep8 = () => 'Pick years';

  constructor(private fb: FormBuilder) {
    this.stepMake = this.fb.group({ q: [''], makes: [[] as string[]] });
    this.stepTypes = this.fb.group({ types: [[] as string[]] });
    this.stepModels = this.fb.group({ models: [[] as string[]] });
    this.stepYears = this.fb.group({ years: [[] as (string | number)[]] });

    this.stepMake.controls['q'].valueChanges.subscribe(() => { this.makePage = 1; });

    this.stepTypes.controls['types'].valueChanges.subscribe((arr: string[]) => {
      this.modelsTypeApi = [];
      this.modelsCountApi = {};
      if (arr && arr.length && this.makesValue.length) {
        const make = this.makesValue[0];
        const body = arr[0];
        if (this.currentStep >= 6) this.getCarModels(make, body);
      }
    });

    this.stepModels.controls['models'].valueChanges.subscribe((arr: string[]) => {
      this.yearsTypeApi = [];
      this.yearsCountApi = {};
      // if (arr && arr.length && this.makesValue.length && this.typesValue.length) {
      //   const make = this.makesValue[0];
      //   const body = this.typesValue[0];
      //   const model = arr[0];
      //   if (this.currentStep >= 7) this.getCarYears(make, body, model);
      // }
    });

    // Persist wizard progress so browser back restores state instead of resetting.
    this.stepMake.controls['makes'].valueChanges.subscribe(() => this.saveDraft());
    this.stepTypes.controls['types'].valueChanges.subscribe(() => this.saveDraft());
    this.stepModels.controls['models'].valueChanges.subscribe(() => this.saveDraft());
    this.stepYears.controls['years'].valueChanges.subscribe(() => this.saveDraft());
    this.stepMake.controls['q'].valueChanges.subscribe(() => this.saveDraft());

    this.restoreDraft();
    this.syncBrowserState(true);
  }

  get makesValue(): string[] { return this.stepMake.controls['makes'].value ?? []; }
  get typesValue(): string[] { return this.stepTypes.controls['types'].value ?? []; }
  get modelsValue(): string[] { return this.stepModels.controls['models'].value ?? []; }
  get yearsValue(): (string | number)[] { return this.stepYears.controls['years'].value ?? []; }
  get selectedCountry(): UICountry | undefined {
    return this.selectedCountryCode
      ? this.gccCountries.find(c => c.code === this.selectedCountryCode)
      : undefined;
  }

  private ctxKey(): string {
    return JSON.stringify({
      role: this.role ?? null,
      country: this.selectedCountryCode ?? null,
      city: this.selectedCities[0] ?? null,
      category: this.category ?? null,
      make: this.makesValue[0] ?? null,
      body: this.typesValue[0] ?? null,
      model: this.modelsValue[0] ?? null,
    });
  }

  private invalidate(reason?: string) {
    this.makesLoaded = false;
    this.make = undefined;

    // City must be re-selected when upstream context changes (country/role/category).
    this.selectedCities = [];

    this.bodyTypesApi = [];
    this.modelsTypeApi = [];
    this.yearsTypeApi = [];
    this.bodyCountsApi = {};
    this.modelsCountApi = {};
    this.yearsCountApi = {};

    this.stepMake.controls['makes'].setValue([]);
    this.stepTypes.controls['types'].setValue([]);
    this.stepModels.controls['models'].setValue([]);
    this.stepYears.controls['years'].setValue([]);
  }

  sortedBodyTypes(): string[] {
    const items = (this.typesApi.length ? this.typesApi : (this.types ?? []));
    const counts = this.typesApi.length ? this.bodyCountsApi : this.bodyCounts;

    console.log(items);

    return [...items].sort((a, b) => {
      const ca = counts[a] ?? 0;
      const cb = counts[b] ?? 0;
      return cb - ca || a.localeCompare(b);
    });
  }

  cityOptions(): string[] {
    return this.selectedCountryCode
      ? (this.citiesByCountry[this.selectedCountryCode] || [])
      : [];
  }

  isCitySelected(c: string) {
    return this.selectedCities.length === 1 && this.selectedCities[0] === c;
  }

  hasAnySelection() { return this.summaryItems().length > 0; }
  isTypeSelected(t: BodyType) { return this.typesValue.includes(t.value); }
  isModelSelected(m: Model) { return this.modelsValue.includes(m.value); }
  isYearSelected(y: string | number) { return this.yearsValue.includes(y); }
  isMakeSelectedApi(m: Make) { return this.makesValue.includes(m.value); }

  isEnabled() { return this.enabled; }
  goTo(i: number) { if (i <= this.maxUnlocked) this.handleStepChange(i); }

  next() {
    if (!this.canNext()) return;
    const ns = Math.min(8, this.currentStep + 1);
    this.maxUnlocked = Math.max(this.maxUnlocked, ns);
    this.handleStepChange(ns);
  }
  prev() {
    const ps = Math.max(1, this.currentStep - 1);
    this.handleStepChange(ps);
  }

  canNext(): boolean {
    switch (this.currentStep) {
      case 1: return !!this.role;
      case 2: return !!this.selectedCountry && this.countryConfirmed;
      case 3: return this.selectedCities.length > 0;
      case 4: return this.category === 'cars';
      case 5: return this.makesValue.length > 0;
      case 6: return this.typesValue.length > 0;
      case 7: return this.modelsValue.length > 0;
      case 8: return this.yearsValue.length > 0;
      default: return false;
    }
  }

  getCarMakes(): void {
    this._carService.getCararMakes(this.ctx).subscribe({
      next: (res) => {
        if (res) {
          this.make = res;
          this.makesLoaded = true;
        }
        this.makesLoaded = true;
      },
      error: (err) => {
        console.error('Error loading car makes:', err);
        this.makesLoaded = true;
      }
    });
  }

  getCarBodyTypes(makeValue: string): void {
    this._carService.getCarBodyTypes(makeValue, this.ctx).subscribe({
      next: (res) => {
        this.bodyTypesApi = res.body_types;
      },
      error: (err) => {
        console.error('Error loading body types:', err);
        this.toast('Failed to load body types. Please try again.');
        this.bodyTypesApi = [];
        this.typesApi = [];
        this.bodyCountsApi = {};
      }
    });
  }

  getCarModels(makeValue: string, bodyTypeValue: string): void {
    this._carService.getCarModels(makeValue, bodyTypeValue, this.ctx).subscribe({
      next: (res) => {
        // console.log('[MODELS RESPONSE]', res);
        this.modelsTypeApi = res.models;
      }
    });
  }

  getCarYears(makeValue: string, bodyTypeValue: string, modelValue: string): void {
    this._carService.getCarYears(makeValue, bodyTypeValue, modelValue, this.ctx).subscribe({
      next: (res) => {
        // console.log('[YEARS RESPONSE]', res);
        this.yearsTypeApi = res?.years ?? [];
        this.computeYearBuckets(this.yearsTypeApi);
        this.stepYears.controls['years'].setValue([]);
      },
      error: (err) => {
        console.error('Error loading years:', err);
        this.toast('Failed to load years. Please try again.');
        this.yearsTypeApi = [];
        this.yearsCountApi = {};
      }
    });
  }

  getYearCount(y: string | number): number {
    return this.yearsCountApi[String(y)] ?? 0;
  }

  private get ctx() {
    return {
      role: this.role ?? undefined,
      country: this.selectedCountryCode ?? undefined,
      city: this.selectedCities[0] ?? undefined,
      category: this.category ?? undefined
    };
  }

  private handleStepChange(nextStep: number) {
    this.currentStep = nextStep;

    const key = this.ctxKey();

    if (nextStep === 5 && isPlatformBrowser(this._platformId)) {
      if (!this.makesLoaded || key !== this.lastCtxKey) {
        this.getCarMakes();
      }
    }

    if (nextStep === 6) {
      const make = this.makesValue[0];
      if (make) {
        this.getCarBodyTypes(make);
      }
    }

    if (nextStep === 7) {
      const make = this.makesValue[0];
      const body = this.typesValue[0];
      if (make && body) {
        this.getCarModels(make, body);
      }
    }

    if (nextStep === 8) {
      const make = this.makesValue[0];
      const body = this.typesValue[0];
      const model = this.modelsValue[0];
      if (make && body && model) {
        this.getCarYears(make, body, model);
      }
    }

    this.lastCtxKey = key;
    this.saveDraft();
    this.syncBrowserState();
  }

  toggleMakeApi(m: Make): void {
    this.stepMake.controls['makes'].setValue([m.value]);

    this.stepTypes.controls['types'].setValue([]);
    this.stepModels.controls['models'].setValue([]);
    this.stepYears.controls['years'].setValue([]);

    this.getCarBodyTypes(m.value);
    this.updateAvailableModels(m);

    this.maxUnlocked = Math.max(this.maxUnlocked, 5);
    this.next();
  }

  toggleType(t: string) {
    this.stepTypes.controls['types'].setValue([t]);
    this.stepModels.controls['models'].setValue([]);
    this.stepYears.controls['years'].setValue([]);

    const selectedMake = this.makesValue[0];
    if (selectedMake) {
      this.getCarModels(selectedMake, t);
      this.maxUnlocked = Math.max(this.maxUnlocked, 7);
      this.next();
    }
  }

  get filteredMakes(): Make[] {
    const q = (this.stepMake.controls['q'].value || '').toLowerCase().trim();
    const list = this.make?.makes ?? [];
    return q ? list.filter(m => m.label.toLowerCase().includes(q)) : list;
  }

  get totalMakePages(): number {
    return Math.max(1, Math.ceil(this.filteredMakes.length / this.pageSize))
  }

  get pagedMakes(): Make[] {
    const start = (this.makePage - 1) * this.pageSize;

    return this.filteredMakes.slice(start, start + this.pageSize);
  }

  nextMakePage() {
    if (this.makePage < this.totalMakePages) this.makePage++;
  }

  prevMakePage() {
    if (this.makePage > 1) this.makePage--;
  }

  private updateAvailableModels(_picked?: Make) {

  }

  submit(): void {
    if (!this.canNext()) return;
    this.carsSelected.emit({
      role: this.role!,
      country: this.selectedCountryCode!,
      city: this.selectedCities[0],
      category: 'cars',
      makes: this.makesValue,
      bodyType: this.typesValue,
      models: this.modelsValue,
      years: this.yearsValue
    });
  }

  stepHint(): string {
    switch (this.currentStep) {
      case 1:
        return 'Choose if you are a buyer, seller or renter.';
      case 2:
        return this.selectedCountry
          ? `Country: ${this.selectedCountry.name} — confirmed`
          : 'Tap a GCC country to continue.';
      case 3:
        return this.selectedCities.length
          ? `City: ${this.selectedCities.join(', ')}`
          : 'Pick one city.';
      case 4:
        return 'Pick a category (Cars).';
      case 5:
        return this.makesValue.length
          ? `Selected make: ${this.makesValue.join(', ')}`
          : 'Select one car make.';
      case 6:
        return this.typesValue.length
          ? `Selected body type: ${this.typesValue.join(', ')}`
          : 'Select one body type.';
      case 7:
        return this.modelsValue.length
          ? `Selected model: ${this.modelsValue.join(', ')}`
          : 'Choose one model.';
      case 8:
        return this.yearsValue.length
          ? `Selected year: ${this.yearsValue.join(', ')}`
          : 'Pick one year/age.';
      default:
        return '';
    }
  }

  summaryItems(): { label: string; value: string }[] {
    const items: { label: string; value: string }[] = [];
    if (this.role) items.push({ label: 'Role', value: this.role });
    if (this.selectedCountry) items.push({ label: 'Country', value: this.selectedCountry.name });
    if (this.category) items.push({ label: 'Category', value: 'Cars' });
    if (this.makesValue.length) items.push({ label: 'Make(s)', value: this.makesValue.join(', ') });
    if (this.typesValue.length) items.push({ label: 'Types', value: this.typesValue.join(', ') });
    if (this.modelsValue.length) items.push({ label: 'Models', value: this.modelsValue.join(', ') });
    if (this.yearsValue.length) items.push({ label: 'Years', value: this.yearsValue.join(', ') });
    return items;
  }

  private toast(message: string, duration = 2500) {
    this._snackBar.open(message, 'OK', {
      duration,
      horizontalPosition: 'center',
      verticalPosition: 'top',
      panelClass: ['bd-toast-info']
    });
  }

  private computeYearBuckets(list: Year[]): void {
    const byYear = new Map<number, number>();

    for (const y of list) {
      const yr = parseInt(y.value, 10);

      if (!Number.isFinite(yr)) continue;

      byYear.set(yr, (byYear.get(yr) ?? 0) + (y.count ?? 0));
    }

    const sumRange = (from: number, to: number) => {
      let sum = 0;
      for (let yy = from; yy <= to; yy++) sum += byYear.get(yy) ?? 0;
      return sum;
    }

    this.yearsCountApi = {
      2025: byYear.get(2025) ?? 0,
      2024: byYear.get(2024) ?? 0,
      2023: byYear.get(2023) ?? 0,
      2022: byYear.get(2022) ?? 0,
      2021: byYear.get(2021) ?? 0,
      2020: byYear.get(2020) ?? 0,
      2019: byYear.get(2019) ?? 0,
      2018: byYear.get(2018) ?? 0,
      2017: byYear.get(2017) ?? 0,
      2016: byYear.get(2016) ?? 0,
      2015: byYear.get(2015) ?? 0,
      2014: byYear.get(2014) ?? 0,
      2013: byYear.get(2013) ?? 0,
      2012: byYear.get(2012) ?? 0,
      2011: byYear.get(2011) ?? 0,
      2010: byYear.get(2010) ?? 0,
      'Older': sumRange(1990, 2009),
    };
  }

  private get currentYear(): number {
    return new Date().getFullYear();
  }

  toggleModel(m: Model) {
    this.stepModels.controls['models'].setValue([m.value]);
    this.stepYears.controls['years'].setValue([]);

    const make = this.makesValue[0];
    const body = this.typesValue[0];
    if (make && body && m?.value) {
      this.getCarYears(make, body, m.value);
    }

    this.maxUnlocked = Math.max(this.maxUnlocked, 8);
    this.next();
    this.saveDraft();
  }

  toggleYear(y: string | number) {
    const current = this.yearsValue;
    const idx = current.indexOf(y);
    if (idx >= 0) {
      current.splice(idx, 1);
    } else {
      current.push(y);
    }
    this.stepYears.controls['years'].setValue([...current]);
    this.saveDraft();
  }

  confirmCountry() { if (!this.selectedCountry) return; this.countryConfirmed = true; this.maxUnlocked = Math.max(this.maxUnlocked, 3); this.next(); this.saveDraft(); }

  selectRole(r: Role) {
    this.role = r;
    this.invalidate('role changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 2);
    this.next();
    this.saveDraft();
  }

  selectCountry(code: CountryCode) {
    this.selectedCountryCode = code;
    this.countryConfirmed = true;
    this.invalidate('country changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 3);
    this.next();
    this.saveDraft();
  }

  toggleCity(c: string) {
    this.invalidate('city changed');
    this.selectedCities = [c];
    this.maxUnlocked = Math.max(this.maxUnlocked, 4);
    this.next();
    this.saveDraft();
  }

  pickCars() {
    this.category = 'cars';
    this.invalidate('category changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 4);
    this.next();
    this.saveDraft();
  }

  private saveDraft(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const draft = {
      currentStep: this.currentStep,
      maxUnlocked: this.maxUnlocked,
      role: this.role,
      countryConfirmed: this.countryConfirmed,
      selectedCountryCode: this.selectedCountryCode,
      category: this.category,
      selectedCities: this.selectedCities,
      q: this.stepMake.controls['q'].value ?? '',
      makes: this.makesValue,
      types: this.typesValue,
      models: this.modelsValue,
      years: this.yearsValue,
    };
    sessionStorage.setItem(this.draftStorageKey, JSON.stringify(draft));
  }

  private restoreDraft(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    try {
      const raw = sessionStorage.getItem(this.draftStorageKey);
      if (!raw) return;
      const draft = JSON.parse(raw);
      this.role = draft?.role ?? null;
      this.countryConfirmed = !!draft?.countryConfirmed;
      this.selectedCountryCode = draft?.selectedCountryCode ?? null;
      this.category = draft?.category ?? null;
      this.selectedCities = Array.isArray(draft?.selectedCities) ? draft.selectedCities : [];
      this.currentStep = Number.isFinite(draft?.currentStep) ? Math.min(8, Math.max(1, draft.currentStep)) : 1;
      this.maxUnlocked = Number.isFinite(draft?.maxUnlocked) ? Math.min(8, Math.max(1, draft.maxUnlocked)) : this.currentStep;

      this.stepMake.controls['q'].setValue(draft?.q ?? '', { emitEvent: false });
      this.stepMake.controls['makes'].setValue(Array.isArray(draft?.makes) ? draft.makes : [], { emitEvent: false });
      this.stepTypes.controls['types'].setValue(Array.isArray(draft?.types) ? draft.types : [], { emitEvent: false });
      this.stepModels.controls['models'].setValue(Array.isArray(draft?.models) ? draft.models : [], { emitEvent: false });
      this.stepYears.controls['years'].setValue(Array.isArray(draft?.years) ? draft.years : [], { emitEvent: false });

      // Rehydrate dependent data for the restored step.
      this.suppressHistoryPush = true;
      this.handleStepChange(this.currentStep);
      this.suppressHistoryPush = false;
    } catch {
      // Ignore malformed drafts to avoid blocking the wizard.
    }
  }

  @HostListener('window:popstate', ['$event'])
  onPopState(event: PopStateEvent): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const st = event.state;
    if (!st || st.flow !== 'wizard' || !st.wizardDraft) return;
    this.suppressHistoryPush = true;
    this.applyDraft(st.wizardDraft);
    this.suppressHistoryPush = false;
  }

  private applyDraft(draft: any): void {
    this.role = draft?.role ?? null;
    this.countryConfirmed = !!draft?.countryConfirmed;
    this.selectedCountryCode = draft?.selectedCountryCode ?? null;
    this.category = draft?.category ?? null;
    this.selectedCities = Array.isArray(draft?.selectedCities) ? draft.selectedCities : [];
    this.currentStep = Number.isFinite(draft?.currentStep) ? Math.min(8, Math.max(1, draft.currentStep)) : 1;
    this.maxUnlocked = Number.isFinite(draft?.maxUnlocked) ? Math.min(8, Math.max(1, draft.maxUnlocked)) : this.currentStep;

    this.stepMake.controls['q'].setValue(draft?.q ?? '', { emitEvent: false });
    this.stepMake.controls['makes'].setValue(Array.isArray(draft?.makes) ? draft.makes : [], { emitEvent: false });
    this.stepTypes.controls['types'].setValue(Array.isArray(draft?.types) ? draft.types : [], { emitEvent: false });
    this.stepModels.controls['models'].setValue(Array.isArray(draft?.models) ? draft.models : [], { emitEvent: false });
    this.stepYears.controls['years'].setValue(Array.isArray(draft?.years) ? draft.years : [], { emitEvent: false });

    this.handleStepChange(this.currentStep);
  }

  private syncBrowserState(replace = false): void {
    if (!isPlatformBrowser(this._platformId) || this.suppressHistoryPush) return;

    const state = {
      flow: 'wizard',
      wizardDraft: {
        currentStep: this.currentStep,
        maxUnlocked: this.maxUnlocked,
        role: this.role,
        countryConfirmed: this.countryConfirmed,
        selectedCountryCode: this.selectedCountryCode,
        category: this.category,
        selectedCities: this.selectedCities,
        q: this.stepMake.controls['q'].value ?? '',
        makes: this.makesValue,
        types: this.typesValue,
        models: this.modelsValue,
        years: this.yearsValue,
      }
    };

    if (replace) {
      window.history.replaceState(state, '');
    } else {
      window.history.pushState(state, '');
    }
  }
}
