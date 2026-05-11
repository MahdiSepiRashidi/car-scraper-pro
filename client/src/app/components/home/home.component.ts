import { Component, inject, ViewChild, ElementRef, AfterViewInit, OnInit, PLATFORM_ID, HostListener } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { NgIf, isPlatformBrowser } from '@angular/common';
import { HeaderComponent } from "../header/header.component";
import { HeroSearchComponent } from "../hero-search/hero-search.component";
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatButtonModule } from '@angular/material/button';
import { CarWizardComponent } from "../car-wizard/car-wizard.component";
import { DOCUMENT } from '@angular/common';
import { CarService } from '../../services/car.service';
import { CarSearchInput } from '../../models/search-input.model';
import { CarSearchRequest } from '../../models/helpers/car-request';
import { Router, RouterModule } from '@angular/router';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [
    HeaderComponent,
    HeroSearchComponent,
    CarWizardComponent,
    FormsModule,
    NgIf,
    MatSnackBarModule,
    MatButtonModule,
    RouterModule
  ],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss'
})
export class HomeComponent implements AfterViewInit, OnInit {
  private _snackBar = inject(MatSnackBar);
  private _doc = inject(DOCUMENT);
  private _carService = inject(CarService);
  private _router = inject(Router);
  private _platformId = inject(PLATFORM_ID);

  @ViewChild(HeroSearchComponent) heroSearch!: HeroSearchComponent;

  showWizard = false;
  ctaHidden = false;

  ngOnInit(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    // If user returns from analysis via browser back, restore wizard section visibility.
    if (sessionStorage.getItem('wizard_draft_v1')) {
      this.showWizard = true;
      this.ctaHidden = true;
    }
  }

  ngAfterViewInit(): void {
    // If wizard is already restored, keep scrolling enabled.
    this.toggleBodyScroll(this.showWizard);
  }

  @HostListener('window:bd:go-home')
  onGoHomeEvent(): void {
    this.showWizard = false;
    this.ctaHidden = false;
    this.toggleBodyScroll(false);
  }

  revealWizard() {
    this.ctaHidden = true;
    this.showWizard = true;
    this.toggleBodyScroll(true);

    setTimeout(() => {
      const el = this._doc.getElementById('wizard-anchor');
      el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 280);
  }

  onCarsSelected(sel: CarSearchInput) {
    const carParams: CarSearchRequest = this.mapWizardToCarParams(sel);
    this._carService.getCars(sel.category, carParams).subscribe({
      next: (res) => {
        if (res)
          this.toast(`Found ${res} results`, 'ok', 3000);

        this._router.navigateByUrl('/analysis');
      },
      error: () => {
        this.toast('Error in receiving results', 'warn', 3000);
      }
    });
  }

  private mapWizardToCarParams(sel: CarSearchInput): CarSearchRequest {
    const params = new CarSearchRequest();

    params.country = sel.country;
    params.city = sel.city.toLowerCase();
    params.role = sel.role;
    params.category = sel.category;

    params.car_makes = sel.makes;
    params.body_types = sel.bodyType;
    params.models = sel.models;

    const yearsArr = this.yearsSelectionToArray(sel.years ?? []);
    params.years = yearsArr

    return params;
  }

  private yearsSelectionToArray(
    selections?: (string | number)[] | null
  ): number[] | null {
    if (!selections?.length) return null;

    const currentYear = new Date().getFullYear();
    const result = new Set<number>();

    const addRange = (from: number, to: number) => {
      const a = Math.min(from, to);
      const b = Math.max(from, to);
      for (let y = a; y <= b; y++) result.add(y);
    };

    for (const s of selections) {
      if (typeof s === 'number') {
        if (Number.isFinite(s)) result.add(s);
        continue;
      }

      const t = String(s).trim().toLowerCase();

      if (/^\d{4}$/.test(t)) {
        result.add(parseInt(t, 10));
        continue;
      }

      if (t === 'new') {
        result.add(currentYear);
        continue;
      }

      const norm = t.replace('–', '-');

      switch (norm) {
        case '1 - 3 years':
          addRange(currentYear - 3, currentYear - 1);
          break;

        case '4 - 6 years':
          addRange(currentYear - 6, currentYear - 4);
          break;

        case '7 - 10 years':
          addRange(currentYear - 9, currentYear - 7);
          break;

        case '+10 years':
        case '10+ years':
        case '≥10 years':
          addRange(2010, currentYear - 10);
          break;

        default: {
          const m = norm.match(/^\+?\s*(\d+)\s*years$/i);
          if (m) {
            const n = parseInt(m[1], 10);
            addRange(currentYear - n, currentYear - 1);
          }
          break;
        }
      }
    }

    if (!result.size) return null;
    return Array.from(result).sort((a, b) => a - b);
  }

  private toggleBodyScroll(enable: boolean) {
    const body = this._doc.body;
    if (!enable) {
      body.classList.add('hide-vertical-scroll');
    } else {
      body.classList.remove('hide-vertical-scroll');
    }
  }

  private toast(message: string, type: 'info' | 'warn' | 'ok' = 'ok', duration = 2500) {
    this._snackBar.open(message, 'OK', {
      duration,
      horizontalPosition: 'center',
      verticalPosition: 'top',
      panelClass: [`bd-toast-${type}`]
    });
  }
}
