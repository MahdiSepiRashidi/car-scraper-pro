import { Component, inject, OnInit, PLATFORM_ID } from '@angular/core';
import { HeaderComponent } from "../header/header.component";
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { CarService } from '../../services/car.service';
import { AnalysisResponse, CarResponse } from '../../models/car-response-model';
import { CommonModule, DecimalPipe, isPlatformBrowser, NgClass, NgFor, NgIf } from '@angular/common';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';

import { Component as NgComponent } from '@angular/core';

@NgComponent({
  standalone: true,
  imports: [MatDialogModule, MatButtonModule],
  template: `
    <h2 mat-dialog-title class="bd-title">Your Smart Agent Awaits</h2>

    <div mat-dialog-content class="bd-content">
      Let our AI agent hunt, verify, negotiate, and secure the best deal,
      while you save time, money, and energy.
    </div>

    <div mat-dialog-actions class="bd-actions">
      <button mat-flat-button color="primary" mat-dialog-close>
        Activate the Hunt
      </button>
    </div>
  `
})
export class AutoCheckDialogComponent { }

type Theme = 'pink' | 'blue';

interface DealCard {
  price: number;
  year: number;
  mileage: number;
  fuel: 'Gasoline' | 'Diesel' | 'Hybrid' | 'Electric';
  posted: string;
  make: string;
  model: string;
  trim: string;
  recommended: boolean;
  theme: Theme;
}

@Component({
  selector: 'app-analysis',
  standalone: true,
  imports: [
    CommonModule,
    HeaderComponent, MatIconModule, MatTabsModule,
    DecimalPipe, NgFor, NgIf, NgClass,
    MatDialogModule, MatButtonModule
  ],
  templateUrl: './analysis.component.html',
  styleUrl: './analysis.component.scss'
})
export class AnalysisComponent implements OnInit {
  private _carService = inject(CarService);
  private _platformId = inject(PLATFORM_ID);
  private dialog = inject(MatDialog);

  readonly Math = Math;

  analysisData: AnalysisResponse | undefined;

  selectedIndex = 0;
  dealsUnlocked = false;
  private programmatic = false;

  ngOnInit(): void {
    if (isPlatformBrowser(this._platformId)) {
      const dataStr = sessionStorage.getItem('analysis_data');
      if (dataStr) this.analysisData = JSON.parse(dataStr);
    }
  }

  deals: DealCard[] = [
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: true, theme: 'pink' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: true, theme: 'blue' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: true, theme: 'pink' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: false, theme: 'pink' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: false, theme: 'blue' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: false, theme: 'pink' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: false, theme: 'blue' },
    { price: 18500, year: 2022, mileage: 35000, fuel: 'Gasoline', posted: '1 week ago', make: 'Toyota', model: 'Camry', trim: 'SE', recommended: false, theme: 'pink' },
  ];

  page = 1;
  pageSize = 8;

  get totalPages(): number {
    return Math.max(1, Math.ceil(this.analysisData?.cars.length! / this.pageSize));
  }
  get pagedDeals(): CarResponse[] | undefined {
    const start = (this.page - 1) * this.pageSize;
    return this.analysisData?.cars.slice(start, start + this.pageSize);
  }

  nextPage() {
    if (this.page < this.totalPages) this.page++;
  }

  prevPage() {
    if (this.page > 1) this.page--;
  }

  goToDealsTab(): void {
    this.dealsUnlocked = true;
    this.selectedIndex = 1;
    this.page = 1;
  }

  openAutoCheckDialog(): void {
    this.dialog.open(AutoCheckDialogComponent, {
      width: '420px',
      panelClass: 'bd-dialog'
    });
  }
}