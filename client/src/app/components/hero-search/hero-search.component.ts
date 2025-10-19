import { CommonModule } from '@angular/common';
import { Component, ElementRef, ViewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
})
export class HeroSearchComponent {
  query = '';
  isListening = false;

  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;

  focusSearch() {
    if (this.qInput?.nativeElement) {
      this.qInput.nativeElement.focus();
    }
  }

  toggleMic(e?: Event) {
    if (e) e.stopPropagation();
    this.isListening = !this.isListening;

    if (this.isListening) this.focusSearch();
  }

  onSubmit() {
    const q = this.query?.trim();
    if (!q) return;
    console.log('Search:', q);
  }

  micOffIcon = `
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
      <rect x="8" y="3" width="8" height="12" rx="4"></rect>
      <path d="M12 19v2"></path>
      <path d="M5 12a7 7 0 0 0 14 0"></path>
    </svg>`;
  micOnIcon = `
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
      <rect x="8" y="3" width="8" height="12" rx="4"></rect>
      <path d="M12 19v2"></path>
      <path d="M5 12a7 7 0 0 0 14 0" stroke-linecap="round"></path>
      <circle cx="19" cy="5" r="2.4" fill="currentColor"></circle>
    </svg>`;
}