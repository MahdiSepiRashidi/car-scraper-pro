// loading.service.ts
import { inject, Injectable } from '@angular/core';
import { NgxSpinnerService } from 'ngx-spinner';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class LoadingService {
  private _spinner = inject(NgxSpinnerService);
  private _visible = false;
  private _startAt = 0;
  private readonly MIN_MS = environment.production ? 0 : 700;

  showGlobal() {
    if (this._visible) return;
    this._visible = true;
    this._startAt = Date.now();
    this._spinner.show('global', {
      type: 'ball-atom',
      bdColor: 'rgba(255,255,255,0.4)',
      color: '#0ea5e9',
      fullScreen: true
    });
  }

  hideGlobal() {
    const elapsed = Date.now() - this._startAt;
    const wait = Math.max(0, this.MIN_MS - elapsed);
    setTimeout(() => {
      this._visible = false;
      this._spinner.hide('global');
    }, wait);
  }

  loading() { this.showGlobal(); }
  idle() { this.hideGlobal(); }
}