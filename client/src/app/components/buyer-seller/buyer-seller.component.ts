import { Component, EventEmitter, Output } from '@angular/core';
import { NgIf } from '@angular/common';

type RoleKey = 'buyer' | 'seller';

@Component({
  selector: 'app-buyer-seller',
  standalone: true,
  imports: [NgIf],
  templateUrl: './buyer-seller.component.html',
  styleUrls: ['./buyer-seller.component.scss']
})
export class BuyerSellerComponent {
  @Output() valueChange = new EventEmitter<RoleKey | null>();
  open = false;
  value: RoleKey | null = null;

  labels: Record<RoleKey, string> = { buyer: 'Buyer', seller: 'Seller' };

  get selectedText(): string | null {
    return this.value ? `${this.labels[this.value]} selected` : null;
  }

  togglePanel() { this.open = !this.open; }

  toggle(k: RoleKey) {
    this.value = (this.value === k) ? null : k;
    this.valueChange.emit(this.value);
  }

  isChecked(k: RoleKey) { return this.value === k; }
}