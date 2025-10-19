import { Component, EventEmitter, inject, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { RouterModule } from '@angular/router';
import { MatSnackBar } from '@angular/material/snack-bar';

export type PlatformKey = 'all' | 'sooqcars' | 'opensooq' | 'dubizzle';
export type SelectedKey = Exclude<PlatformKey, 'all'>;

@Component({
  selector: 'app-source-picker',
  standalone: true,
  imports: [
    NgFor, RouterModule, NgIf
  ],
  templateUrl: './source-picker.component.html',
  styleUrls: ['./source-picker.component.scss']
})
export class SourcePickerComponent {
  @Input() value: SelectedKey[] = [];
  @Output() valueChange = new EventEmitter<SelectedKey[]>();

  openSources = false;

  private _snackbar = inject(MatSnackBar);

  platforms: { key: PlatformKey; label: string; desc: string }[] = [
    { key: 'all', label: 'All Sources', desc: 'Select all platforms for comprehensive search' },
    { key: 'sooqcars', label: 'Sooq Cars', desc: 'Premium car marketplace' },
    { key: 'opensooq', label: 'Sooq Al Maftooh', desc: 'Open marketplace for vehicles' },
    { key: 'dubizzle', label: 'Dubizzle', desc: 'Leading classifieds platform' },
  ];

  private allKeys: SelectedKey[] = ['sooqcars', 'opensooq', 'dubizzle'];

  get selectedCount(): number { return this.value.length; }

  togglePanel() { this.openSources = !this.openSources; }

  toggle(key: PlatformKey) {
    const set = new Set<SelectedKey>(this.value);

    if (key === 'all') {
      if (set.size === this.allKeys.length) set.clear();
      else { set.clear(); this.allKeys.forEach(k => set.add(k)); }
    } else {
      const k = key as SelectedKey;
      set.has(k) ? set.delete(k) : set.add(k);
    }

    this.value = Array.from(set);
    this.valueChange.emit(this.value);
  }

  isChecked(key: PlatformKey): boolean {
    if (key === 'all') return this.value.length === this.allKeys.length;
    return this.value.includes(key as SelectedKey);
  }
}