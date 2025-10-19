import { Component, EventEmitter, Input, Output, inject } from '@angular/core';
import { NgIf, isPlatformBrowser } from '@angular/common';
import { PLATFORM_ID } from '@angular/core';
import { NgxSliderModule, Options } from '@angular-slider/ngx-slider';

@Component({
  selector: 'app-safe-slider',
  standalone: true,
  imports: [NgIf, NgxSliderModule],
  template: `
    <ng-container *ngIf="isBrowser; else ssr">
      <ngx-slider
        [(value)]="min"
        [(highValue)]="max"
        [options]="options"
        (valueChange)="onMinChange($event)"
        (highValueChange)="onMaxChange($event)"
        >
      </ngx-slider>
    </ng-container>

    <ng-template #ssr>
      <div class="slider-ssr-fallback">
        {{min}} - {{max}}
      </div>
    </ng-template>
  `
})
export class SafeSliderComponent {
  private _platformId = inject(PLATFORM_ID);
  isBrowser = isPlatformBrowser(this._platformId);

  @Input() min = 0;
  @Input() max = 400000;
  @Input() options: Options = { floor: 0, ceil: 400000, step: 1000 };

  @Output() minChange = new EventEmitter<number>();
  @Output() maxChange = new EventEmitter<number>();

  onMinChange(v: number): void {
    this.minChange.emit(v);
  }

  onMaxChange(v: number): void {
    this.maxChange.emit(v);
  }
}