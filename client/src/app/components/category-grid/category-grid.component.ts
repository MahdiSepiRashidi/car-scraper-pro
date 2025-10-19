import { Component, EventEmitter, inject, Input, Output } from '@angular/core';
import { RouterModule } from '@angular/router';
import { SelectedKey } from '../source-picker/source-picker.component';
import { MatSnackBar } from '@angular/material/snack-bar';

type Cat = {
  key: string;
  label: string;
  desc: string;
  disabled: boolean;
  path?: string;
  icon?: string;
};

@Component({
  selector: 'app-category-grid',
  standalone: true,
  imports: [
    RouterModule
  ],
  templateUrl: './category-grid.component.html',
  styleUrl: './category-grid.component.scss'
})
export class CategoryGridComponent {
  @Input() platforms: SelectedKey[] = [];
  @Output() categorySelected = new EventEmitter<string>();

  private _snackbar = inject(MatSnackBar);
  openCats = false; // باز باشد مثل طرح

  buildQueryParams() {
    return this.platforms.length ? { platforms: this.platforms } : {};
  }

  categories: Cat[] = [
    { key: 'cars', label: 'Cars', desc: 'Cars, SUVs, and vehicles', disabled: false, path: '/search' },
    { key: 'motorcycles', label: 'Motorcycles', desc: 'Bikes and scooters', disabled: true },
    { key: 'laptops', label: 'Laptops & Mobile', desc: 'Electronics and devices', disabled: true },
    { key: 'clothes', label: 'Clothes', desc: 'Fashion and apparel', disabled: true },
    { key: 'furniture', label: 'Furniture', desc: 'Home and office furniture', disabled: true },
    { key: 'electronics', label: 'Electronics', desc: 'Gadgets and appliances', disabled: true },
  ];

  selectCategory(catKey: string) {
    if (!this.platforms.length) {
      this._snackbar.open('Please choose at least one source first', 'OK', {
        verticalPosition: 'top',
        horizontalPosition: 'center',
        duration: 5000
      });
      return;
    }
    this.categorySelected.emit(catKey);
  }
}