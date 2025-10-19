
import { Component, OnDestroy, OnInit, PLATFORM_ID, inject } from '@angular/core';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormControl, Validators } from '@angular/forms';
import { isPlatformBrowser, NgFor } from '@angular/common';
import { RouterLink, ActivatedRoute, RouterModule } from '@angular/router';

import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatInputModule } from '@angular/material/input';
import { MatIconModule } from '@angular/material/icon';
import { MatOptionModule } from '@angular/material/core';
import { MatSliderModule } from '@angular/material/slider';

import { NgxSliderModule, Options } from '@angular-slider/ngx-slider';

import { CarService } from '../../services/car.service';
import { CarSearchRequest } from '../../models/helpers/car-request';
import { CarResponse } from '../../models/car-response-model';
import { carDictionary, CarModel, CarTrim } from '../../models/car.model';
import {
  BODY_CONDITION_OPTIONS,
  BODY_TYPE_OPTIONS,
  CITY_OPTIONS,
  COLOR_OPTIONS,
  FUEL_TYPE_OPTIONS,
  OVERALL_CONDITION_OPTIONS,
  PAINT_CONDITION_OPTIONS,
  TRANSMISSION_OPTIONS,
  OptionItem
} from '../../models/filter.options';

import { SafeSliderComponent } from '../safe-slider/safe-slider.component';
import { map, Subscription } from 'rxjs';
import { CarCardComponent } from "../car-card/car-card.component";

const STORAGE_KEY = 'car_search_form_v1';

@Component({
  selector: 'app-search',
  standalone: true,
  imports: [
    ReactiveFormsModule, FormsModule, NgFor, RouterLink,
    MatFormFieldModule, MatSelectModule, MatInputModule, MatIconModule, MatOptionModule, MatSliderModule,
    NgxSliderModule, SafeSliderComponent,
    RouterModule,
    CarCardComponent
  ],
  templateUrl: './search.component.html',
  styleUrl: './search.component.scss'
})
export class SearchComponent implements OnInit, OnDestroy {
  private _fB = inject(FormBuilder);
  private _carService = inject(CarService);
  private _platformId = inject(PLATFORM_ID);
  private _subs: Subscription[] = [];
  router = inject(ActivatedRoute);

  carParams: CarSearchRequest | undefined;
  subscribed: Subscription | undefined;
  cars: CarResponse[] | undefined;

  models: CarModel[] = [];
  trims: CarTrim[] = [];

  selectedMake = '';
  selectedModel = '';
  selectedTrim = '';

  carDictionary = carDictionary;

  bodyConditionOptions: OptionItem[] = BODY_CONDITION_OPTIONS;
  bodyTypeOptions: OptionItem[] = BODY_TYPE_OPTIONS;
  paintConditionOptions: OptionItem[] = PAINT_CONDITION_OPTIONS;
  overallConditionOptions: OptionItem[] = OVERALL_CONDITION_OPTIONS;
  exteriorColorOptions: OptionItem[] = COLOR_OPTIONS;
  interiorColorOptions: OptionItem[] = COLOR_OPTIONS;
  fuelTypeOptions: OptionItem[] = FUEL_TYPE_OPTIONS;
  transmissionOptions: OptionItem[] = TRANSMISSION_OPTIONS;
  cityOptions: OptionItem[] = CITY_OPTIONS;

  seatsOptions = [
    { label: 'Any', value: '' },   // 👈 extra option
    ...Array.from({ length: 8 }, (_, i) => ({
      label: String(i + 2),
      value: i + 2
    }))
  ];

  platformOptions = [
    { label: 'Sooq Cars', value: 'sooq-cars' },
    { label: 'Sooq Al Maftooh', value: 'sooqolmaftooh' },
    { label: 'Dubizzle', value: 'dubizzle' },
  ];

  readonly kilometersMin = 0;
  readonly kilometersMax = 400000;

  kilometersRange: number[] = [0, 300000];
  kmOptions: Options = {
    floor: 0, ceil: 400000, step: 50000, showTicks: true,
    translate: (v: number) => v.toLocaleString() + ' km'
  };

  filterFg = this._fB.group({
    bodyConditionCtrl: [''],
    bodyTypeCtrl: [''],
    carMakeCtrl: ['', [Validators.required]],
    cityCtrl: [''],
    overallConditionCtrl: [''],
    exteriorColorCtrl: [''],
    fuelCtrl: [''],
    interiorColorCtrl: [''],

    kilometersMinCtrl: [this.kilometersMin],
    kilometersMaxCtrl: [this.kilometersMax],

    modelCtrl: ['', [Validators.required]],
    neighborhoodCtrl: [''],
    numberOfSeetsCtrl: [''],
    paintCtrl: [''],
    technologyOptionsCtrl: [''],
    transmissionCtrl: [''],
    trimCtrl: [''],
    yearCtrl: [2020, [Validators.required]],
    exteriorOptionsCtrl: [''],
    interiorOptionsCtrl: ['']
  });

  get BodyConditionCtrl() { return this.filterFg.get('bodyConditionCtrl') as FormControl; }
  get BodyTypeCtrl() { return this.filterFg.get('bodyTypeCtrl') as FormControl; }
  get CarMakeCtrl() { return this.filterFg.get('carMakeCtrl') as FormControl; }
  get CityCtrl() { return this.filterFg.get('cityCtrl') as FormControl; }
  get OverallConditionCtrl() { return this.filterFg.get('overallConditionCtrl') as FormControl; }
  get ExteriorColorCtrl() { return this.filterFg.get('exteriorColorCtrl') as FormControl; }
  get FuelCtrl() { return this.filterFg.get('fuelCtrl') as FormControl; }
  get InteriorColorCtrl() { return this.filterFg.get('interiorColorCtrl') as FormControl; }
  get KilometersMinCtrl() { return this.filterFg.get('kilometersMinCtrl') as FormControl; }
  get KilometersMaxCtrl() { return this.filterFg.get('kilometersMaxCtrl') as FormControl; }
  get ModelCtrl() { return this.filterFg.get('modelCtrl') as FormControl; }
  get NeighborhoodCtrl() { return this.filterFg.get('neighborhoodCtrl') as FormControl; }
  get NumberOfSeatsCtrl() { return this.filterFg.get('numberOfSeetsCtrl') as FormControl; }
  get PaintCtrl() { return this.filterFg.get('paintCtrl') as FormControl; }
  get TechnologyOptionsCtrl() { return this.filterFg.get('technologyOptionsCtrl') as FormControl; }
  get TransmissionCtrl() { return this.filterFg.get('transmissionCtrl') as FormControl; }
  get TrimCtrl() { return this.filterFg.get('trimCtrl') as FormControl; }
  get YearCtrl() { return this.filterFg.get('yearCtrl') as FormControl; }
  get ExteriorOptionsCtrl() { return this.filterFg.get('exteriorOptionsCtrl') as FormControl; }
  get InteriorOptionsCtrl() { return this.filterFg.get('interiorOptionsCtrl') as FormControl; }

  ngOnInit(): void {
    this.carParams = new CarSearchRequest();

    const qp = this.router.snapshot.queryParamMap;

    let platforms = qp.getAll('platforms');

    if (!platforms.length) {
      const singular = qp.getAll('platform');
      if (singular.length) platforms = singular;
      else {
        const csv = qp.get('platforms') || qp.get('platform');
        if (csv) platforms = csv.split(',').map(s => s.trim()).filter(Boolean);
      }
    }

    this.carParams.platforms = platforms;

    this.carParams.kilometers = {
      min: this.KilometersMinCtrl.value,
      max: this.KilometersMaxCtrl.value
    };

    this.getValue();

    this.filterFg.get('carMakeCtrl')?.valueChanges.subscribe(v => {
      this.setValue(v);
    });

    this.onMakeChange(this.CarMakeCtrl.value);
    this.onModelChange(this.ModelCtrl.value);

    this.restoreFormFromStorage();

    this._subs.push(
      this.filterFg.valueChanges
        .pipe()
        .subscribe(() => this.persistForm())
    );
  }

  ngOnDestroy(): void {
    this._subs.forEach(s => s.unsubscribe());
    this.persistForm();
  }

  setValue(value: string | null | undefined): void {
    if (isPlatformBrowser(this._platformId)) {
      localStorage.setItem('car_make', value ?? '');
    }
  }

  getValue(): void {
    if (isPlatformBrowser(this._platformId)) {
      const saved = localStorage.getItem('car_make');
      if (saved) {
        this.filterFg.get('carMakeCtrl')?.setValue(saved, { emitEvent: false });
      }
    }
  }

  onMakeChange(makeValue: string): void {
    const make = carDictionary.find(m => m.value === makeValue);
    this.models = make ? make.models : [];
    this.trims = [];
    this.selectedModel = '';
    this.selectedTrim = '';
  }

  onModelChange(modelValue: string): void {
    const model = this.models.find(m => m.value === modelValue);
    this.trims = model ? model.trims : [];
    this.selectedTrim = '';
  }

  // getCars(): void {
  //   const category: string | null = this.router.snapshot.paramMap.get('category');

  //   this.updateCarParams(category ?? undefined);

  //   if (this.carParams && category) {
  //     this.subscribed = this._carService.getCars(category, this.carParams)
  //       .pipe(
  //         map(res => [...res].sort((a, b) =>
  //           new Date(b.posted_at).getTime() - new Date(a.posted_at).getTime()
  //         ))
  //       ).subscribe({
  //         next: (res) => {
  //           this.cars = res;
  //         }
  //       })
  //   }
  // }

  updateCarParams(category?: string): void {
    if (!this.carParams) return;

    this.carParams.body_condition = this.BodyConditionCtrl.value;
    this.carParams.body_types = this.BodyTypeCtrl.value;
    this.carParams.car_makes = this.CarMakeCtrl.value;
    if (category)
      this.carParams.category = category;
    this.carParams.city = this.CityCtrl.value;
    this.carParams.condition = this.OverallConditionCtrl.value;
    this.carParams.exterior_color = this.ExteriorColorCtrl.value;
    this.carParams.fuel = this.FuelCtrl.value;
    this.carParams.interior_color = this.InteriorColorCtrl.value;
    if (this.carParams.kilometers) {
      this.carParams.kilometers.min = this.KilometersMinCtrl.value;
      this.carParams.kilometers.max = this.KilometersMaxCtrl.value;
    }
    this.carParams.models = this.ModelCtrl.value;
    this.carParams.neighborhood = this.NeighborhoodCtrl.value;
    this.carParams.number_of_seats = this.NumberOfSeatsCtrl.value;
    this.carParams.paint = this.PaintCtrl.value;
    this.carParams.technology_options = this.TechnologyOptionsCtrl.value;
    this.carParams.transmission = this.TransmissionCtrl.value;
    this.carParams.trim = this.TrimCtrl.value;
    this.carParams.years = this.YearCtrl.value;
    this.carParams.exterior_options = this.ExteriorOptionsCtrl.value;
    this.carParams.interior_options = this.InteriorOptionsCtrl.value;
  }

  kmDisplay(value: number): string {
    return `${value.toLocaleString()} km`;
  }

  private persistForm(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const raw = this.filterFg.getRawValue();
    localStorage.setItem(STORAGE_KEY, JSON.stringify(raw));
  }

  private restoreFormFromStorage(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return;

    try {
      const saved = JSON.parse(raw);

      if (saved.carMakeCtrl) {
        this.CarMakeCtrl.setValue(saved.carMakeCtrl, { emitEvent: false });
        this.onMakeChange(saved.carMakeCtrl);
      }

      if (saved.modelCtrl) {
        const exists = this.models.some(m => m.value === saved.modelCtrl);
        if (exists) {
          this.ModelCtrl.setValue(saved.modelCtrl, { emitEvent: false });
          this.onModelChange(saved.modelCtrl);
        } else {
          this.ModelCtrl.reset('', { emitEvent: false });
        }
      }

      if (saved.trimCtrl) {
        const exists = this.trims.some(t => t.value === saved.trimCtrl);
        if (exists) this.TrimCtrl.setValue(saved.trimCtrl, { emitEvent: false });
        else this.TrimCtrl.reset('', { emitEvent: false });
      }

      this.filterFg.patchValue({
        bodyConditionCtrl: saved.bodyConditionCtrl ?? '',
        bodyTypeCtrl: saved.bodyTypeCtrl ?? '',
        cityCtrl: saved.cityCtrl ?? '',
        overallConditionCtrl: saved.overallConditionCtrl ?? '',
        exteriorColorCtrl: saved.exteriorColorCtrl ?? '',
        fuelCtrl: saved.fuelCtrl ?? '',
        interiorColorCtrl: saved.interiorColorCtrl ?? '',
        kilometersMinCtrl: saved.kilometersMinCtrl ?? this.kilometersMin,
        kilometersMaxCtrl: saved.kilometersMaxCtrl ?? this.kilometersMax,
        neighborhoodCtrl: saved.neighborhoodCtrl ?? '',
        numberOfSeetsCtrl: saved.numberOfSeetsCtrl ?? 5,
        paintCtrl: saved.paintCtrl ?? '',
        technologyOptionsCtrl: saved.technologyOptionsCtrl ?? '',
        transmissionCtrl: saved.transmissionCtrl ?? '',
        yearCtrl: saved.yearCtrl ?? 2020,
        exteriorOptionsCtrl: saved.exteriorOptionsCtrl ?? '',
        interiorOptionsCtrl: saved.interiorOptionsCtrl ?? ''
      }, { emitEvent: false });

      this.updateCarParams();

    } catch {
      localStorage.removeItem(STORAGE_KEY);
    }
  }
}