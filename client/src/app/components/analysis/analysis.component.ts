import { Component, OnInit, PLATFORM_ID, inject, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule, DecimalPipe, isPlatformBrowser } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';

import { HeaderComponent } from '../header/header.component';
import { CarService } from '../../services/car.service';
import { AnalysisResponse, CarResponse } from '../../models/car-response-model';
import { AutoCheckDialogComponent } from './auto-check-dialog/auto-check-dialog.component';

@Component({
  selector: 'app-analysis',
  standalone: true,
  imports: [
    CommonModule,
    HeaderComponent,
    MatIconModule,
    MatTabsModule,
    DecimalPipe,
    MatDialogModule,
    MatButtonModule
  ],
  templateUrl: './analysis.component.html',
  styleUrls: ['./analysis.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AnalysisComponent implements OnInit {
  private readonly _carService = inject(CarService);
  private readonly _platformId = inject(PLATFORM_ID);
  private readonly dialog = inject(MatDialog);

  readonly Math = Math;

  analysisData: AnalysisResponse | undefined;

  selectedIndex = 0;
  dealsUnlocked = false;

  page = 1;
  pageSize = 8;

  ngOnInit(): void {
    if (isPlatformBrowser(this._platformId)) {
      const dataStr = sessionStorage.getItem('analysis_data');
      if (dataStr) this.analysisData = JSON.parse(dataStr);
    }
  }

  get totalPages(): number {
    const len = this.analysisData?.cars?.length ?? 0;
    return Math.max(1, Math.ceil(len / this.pageSize));
  }

  get pagedDeals(): CarResponse[] {
    const cars = this.analysisData?.cars ?? [];
    const start = (this.page - 1) * this.pageSize;
    return cars.slice(start, start + this.pageSize);
  }

  nextPage(): void {
    if (this.page < this.totalPages) this.page++;
  }

  prevPage(): void {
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
      panelClass: 'bd-dialog',
    });
  }
}