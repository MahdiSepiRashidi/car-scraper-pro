import { Component, EventEmitter, Input, Output, OnInit, inject, PLATFORM_ID } from '@angular/core';
import { CommonModule, isPlatformBrowser } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { CarSearchInput } from '../../models/search-input.model';
import { CarService } from '../../services/car.service';
import { environment } from '../../../environments/environment';
import { BodyType, Make, MakeResponse, Model, Year } from '../../models/car-data.model';
import { MatIconModule } from '@angular/material/icon';
import { trigger, transition, style, animate, query, group } from '@angular/animations';
import { CountryCode, Role, UICountry } from '../../models/types';
import { CITIES_BY_COUNTRIES, GCC_COUNTRIES } from '../../models/gcc-locations';

@Component({
  selector: 'app-car-wizard',
  standalone: true,
  imports: [CommonModule, FormsModule, ReactiveFormsModule, MatButtonModule, MatSnackBarModule, MatIconModule],
  templateUrl: './car-wizard.component.html',
  styleUrls: ['./car-wizard.component.scss'],
  animations: [
    trigger('stepAnimation', [
      transition(':increment', [
        query(':enter, :leave', [style({ position: 'absolute', width: '100%' })], { optional: true }),
        query(':enter', [style({ transform: 'translateX(100%)', opacity: 0 })], { optional: true }),
        group([
          query(':leave', [
            animate('300ms cubic-bezier(0.4, 0.0, 0.2, 1)', style({ transform: 'translateX(-30%)', opacity: 0 }))
          ], { optional: true }),
          query(':enter', [
            animate('380ms 50ms cubic-bezier(0.2, 0.8, 0.2, 1)', style({ transform: 'translateX(0)', opacity: 1 }))
          ], { optional: true })
        ])
      ]),
      transition(':decrement', [
        query(':enter, :leave', [style({ position: 'absolute', width: '100%' })], { optional: true }),
        query(':enter', [style({ transform: 'translateX(-100%)', opacity: 0 })], { optional: true }),
        group([
          query(':leave', [
            animate('300ms cubic-bezier(0.4, 0.0, 0.2, 1)', style({ transform: 'translateX(30%)', opacity: 0 }))
          ], { optional: true }),
          query(':enter', [
            animate('380ms 50ms cubic-bezier(0.2, 0.8, 0.2, 1)', style({ transform: 'translateX(0)', opacity: 1 }))
          ], { optional: true })
        ])
      ])
    ])
  ]
})
export class CarWizardComponent {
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
  yearOptions: (string | number)[] = ['new', '1 - 3 Years', '4 - 6 Years', '7 - 10 Years', '+10 Years'];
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


  getCarMakes(): void {
    this._carService.getCararMakes(this.ctx).subscribe({
      next: (res) => {
        if (res && res.makes && res.makes.length > 0) {
          this.make = res;
          this.makesLoaded = true;
        } else {
          this.toast('No car found.');
        }
        this.makesLoaded = true;
      },
      error: (err) => {
        console.error('Error loading car makes:', err);
        this.toast('Failed to load car makes.');
        this.makesLoaded = true;
      }
    });
  }

  getCarBodyTypes(makeValue: string): void {
    this._carService.getCarBodyTypes(makeValue, this.ctx).subscribe({
      next: (res) => {
        if (res && res.body_types && res.body_types.length > 0) {
          this.bodyTypesApi = res.body_types;
        } else {
          this.bodyTypesApi = [];
          this.toast('No car found.');
        }
      },
      error: (err) => {
        console.error('Error loading body types:', err);
        this.toast('Failed to load body types.');
        this.bodyTypesApi = [];
        this.typesApi = [];
        this.bodyCountsApi = {};
      }
    });
  }

  getCarModels(makeValue: string, bodyTypeValue: string): void {
    this._carService.getCarModels(makeValue, bodyTypeValue, this.ctx).subscribe({
      next: (res) => {
        if (res && res.models && res.models.length > 0) {
          this.modelsTypeApi = res.models;
        } else {
          this.modelsTypeApi = [];
          this.toast('No car found.');
        }
      },
      error: (err) => {
        console.error('Error loading models:', err);
        this.toast('Failed to load models.');
        this.modelsTypeApi = [];
      }
    });
  }

  getCarYears(makeValue: string, bodyTypeValue: string, modelValue: string): void {
    this._carService.getCarYears(makeValue, bodyTypeValue, modelValue, this.ctx).subscribe({
      next: (res) => {
        if (res && res.years && res.years.length > 0) {
          this.yearsTypeApi = res.years;
          this.computeYearBuckets(this.yearsTypeApi);
          this.stepYears.controls['years'].setValue([]);
        } else {
          this.yearsTypeApi = [];
          this.toast('No car found.');
        }
      },
      error: (err) => {
        console.error('Error loading years:', err);
        this.toast('Failed to load years.');
        this.yearsTypeApi = [];
        this.yearsCountApi = {};
      }
    });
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

    const cy = this.currentYear;

    const sumRange = (from: number, to: number) => {
      let sum = 0;
      for (let yy = from; yy <= to; yy++) sum += byYear.get(yy) ?? 0;
      return sum;
    }

    this.yearsCountApi = {
      'new': byYear.get(cy) ?? 0,
      '1 - 3 Years': sumRange(cy - 3, cy - 1),
      '4 - 6 Years': sumRange(cy - 6, cy - 4),
      '7 - 10 Years': sumRange(cy - 9, cy - 7),
      '+10 Years': sumRange(2010, 2015),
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
  }

  toggleYear(y: string | number) {
    this.stepYears.controls['years'].setValue([y]);
  }

  confirmCountry() { if (!this.selectedCountry) return; this.countryConfirmed = true; this.maxUnlocked = Math.max(this.maxUnlocked, 3); this.next(); }

  selectRole(r: Role) {
    this.role = r;
    this.invalidate('role changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 2);
    this.next();
  }

  selectCountry(code: CountryCode) {
    this.selectedCountryCode = code;
    this.countryConfirmed = true;
    this.invalidate('country changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 3);
    this.next();
  }

  toggleCity(c: string) {
    this.selectedCities = [c];
    this.invalidate('city changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 4);
    this.next();
  }

  pickCars() {
    this.category = 'cars';
    this.invalidate('category changed');
    this.maxUnlocked = Math.max(this.maxUnlocked, 4);
    this.next();
  }
}