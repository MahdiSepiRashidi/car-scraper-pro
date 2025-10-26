// loading.service.ts
import { inject, Injectable } from '@angular/core';
import { NgxSpinnerService } from 'ngx-spinner';

@Injectable({ providedIn: 'root' })
export class LoadingService {
  private _spinner = inject(NgxSpinnerService);

  showGlobal() {
    this._spinner.show('global', {
      type: 'ball-atom',
      bdColor: 'rgba(255, 255, 255, 0.4)',
      color: '#0ea5e9',
      fullScreen: true
    });
  }

  hideGlobal() {
    this._spinner.hide('global');
  }

  loading() { this.showGlobal(); }
  idle() { this.hideGlobal(); }
}