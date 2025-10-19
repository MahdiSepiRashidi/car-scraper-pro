import { Component, Input } from '@angular/core';
import { RouterModule } from '@angular/router';
import { CarResponse } from '../../models/car-response-model';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-car-card',
  imports: [
    RouterModule, CommonModule
  ],
  templateUrl: './car-card.component.html',
  styleUrl: './car-card.component.scss'
})
export class CarCardComponent {
  @Input('carInput') carInput: CarResponse | undefined;

  toTitleCase(v: string | null | undefined): string {
    if (!v) return '';
    return v
      .replace(/_/g, ' ')
      .split(' ')
      .map(s => s ? s[0].toUpperCase() + s.slice(1) : s)
      .join(' ');
  }
}

