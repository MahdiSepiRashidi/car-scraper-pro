import {
  AfterViewInit,
  Component,
  ElementRef,
  Inject,
  PLATFORM_ID,
  QueryList,
  ViewChildren,
} from '@angular/core';
import { CommonModule, isPlatformBrowser } from '@angular/common';
import { RouterModule } from '@angular/router';
import { HeaderComponent } from '../header/header.component';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { MatTooltip, MatTooltipModule } from '@angular/material/tooltip';

type IconName = 'search' | 'shield' | 'aim' | 'scout' | 'verify' | 'chat' | 'deal';

type Step = {
  id: number;
  title: string;
  desc: string;
  icon: IconName;
};

@Component({
  selector: 'app-how-it-work',
  standalone: true,
  imports: [
    CommonModule, RouterModule, HeaderComponent,
    MatTooltipModule
  ],
  templateUrl: './how-it-works.component.html',
  styleUrls: ['./how-it-works.component.scss'],
})
export class HowItWorkComponent implements AfterViewInit {
  isBrowser = false;

  private currentTooltip: MatTooltip | null = null;

  constructor(
    @Inject(PLATFORM_ID) platformId: Object,
    private sanitizer: DomSanitizer
  ) {
    this.isBrowser = isPlatformBrowser(platformId);
  }

  private readonly ICONS: Record<IconName, string> = {
    search: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" stroke="currentColor" stroke-width="1.8" fill="none"/><path d="M20 20L16.5 16.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`,
    shield: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 3v5c0 5-3 8-8 10C7 19 4 16 4 11V6l8-3z" stroke="currentColor" stroke-width="1.6" fill="none"/></svg>`,
    aim: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M12 4v4M20 12h-4M12 20v-4M4 12h4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>`,
    scout: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" stroke="currentColor" stroke-width="1.8" fill="none"/><path d="M20 20L16.5 16.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`,
    verify: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12l6 6L20 6" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    chat: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15a3 3 0 0 1-3 3H9l-4 3v-3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v9z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/></svg>`,
    deal: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 12l3 3 7-7" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  };

  featureChips = [
    { label: 'Cross-market scouting', icon: 'search' as const },
    { label: 'Listing validation', icon: 'shield' as const },
    { label: 'Seller follow-ups', icon: 'chat' as const },
    { label: 'Smart negotiation', icon: 'aim' as const },
  ];

  steps: Step[] = [
    {
      id: 1,
      title: 'Scan & Compare',
      desc:
        'The agent scans platforms across the region and compares prices with precision — no more chasing ghosts.',
      icon: 'scout',
    },
    {
      id: 2,
      title: 'Validate & Filter',
      desc:
        'Outdated or suspicious listings are filtered out — only valid options remain.',
      icon: 'verify',
    },
    {
      id: 3,
      title: 'Follow up & Negotiate',
      desc:
        'It opens conversations with advertisers and negotiates smartly to secure true value.',
      icon: 'chat',
    },
    {
      id: 4,
      title: 'Notify & Deliver',
      desc:
        'Once the deal is locked, you’re notified instantly. Soon: remote inspections via seller videos.',
      icon: 'deal',
    },
  ];

  benefits = [
    { k: 'Avg. savings', v: '12–28%' },
    { k: 'Listings verified', v: '1.2M+' },
    { k: 'Response time', v: '< 60s' },
  ];

  @ViewChildren('revealEl', { read: ElementRef }) revealEls!: QueryList<ElementRef>;

  ngAfterViewInit(): void {
    if (!this.isBrowser) return;

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            (e.target as HTMLElement).classList.add('in-view');
            obs.unobserve(e.target);
          }
        });
      },
      { threshold: 0.15 }
    );

    this.revealEls.forEach((el) => obs.observe(el.nativeElement));
  }

  scrollToSteps() {
    if (!this.isBrowser) return;
    document.getElementById('hiw-steps')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start',
    });
  }

  icon(name: IconName): SafeHtml {
    return this.sanitizer.bypassSecurityTrustHtml(this.ICONS[name]);
  }

  onFeatureEnter(tip: MatTooltip) {
    if (this.currentTooltip && this.currentTooltip !== tip) {
      this.currentTooltip.hide(0);
    }
    this.currentTooltip = tip;
    tip.show(0);
  }

  onFeatureLeave(tip: MatTooltip) {
    tip.hide(0);
    if (this.currentTooltip === tip) {
      this.currentTooltip = null;
    }
  }
}