import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class LoadingService {
  private _activeCount = 0;
  private _visible = false;
  private _startAt = 0;
  private readonly MIN_MS = environment.production ? 0 : 400;

  private _active$ = new BehaviorSubject<boolean>(false);
  active$ = this._active$.asObservable();

  showGlobal(): void {
    this._activeCount++;
    if (!this._visible) {
      this._visible = true;
      this._startAt = Date.now();
      this._active$.next(true);
    }
  }

  hideGlobal(): void {
    if (this._activeCount > 0) this._activeCount--;
    if (this._activeCount > 0) return;

    const elapsed = Date.now() - this._startAt;
    const wait = Math.max(0, this.MIN_MS - elapsed);
    setTimeout(() => {
      this._visible = false;
      this._active$.next(false);
    }, wait);
  }

  loading() { this.showGlobal(); }
  idle() { this.hideGlobal(); }
}