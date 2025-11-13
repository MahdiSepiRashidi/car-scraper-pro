import { CommonModule, isPlatformBrowser } from '@angular/common';
import {
  AfterViewInit, ChangeDetectionStrategy, ChangeDetectorRef, Component,
  ElementRef, HostListener, NgZone, OnDestroy, PLATFORM_ID, ViewChild, DestroyRef, inject
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ChatService } from '../../services/chat.service';
import { Bubble } from '../../models/types';
import { signal } from '@angular/core';
import { Router, RouterModule } from '@angular/router';
import { CarWizardComponent } from '../car-wizard/car-wizard.component';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [
    CommonModule, FormsModule, RouterModule,
    CarWizardComponent
  ],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeroSearchComponent implements AfterViewInit, OnDestroy {
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly _zone = inject(NgZone);
  private readonly _platformId = inject(PLATFORM_ID);
  private readonly _destroyRef = inject(DestroyRef);
  private readonly _chatService = inject(ChatService);
  private readonly router = inject(Router);

  private readonly MOBILE_TEXT = 'Ready when you are';
  private readonly DESKTOP_TEXT = '✨ Ask me anything about deals and offers! Ready when you are. ';
  private mo?: MutationObserver;

  @ViewChild('barRef') barRef!: ElementRef<HTMLDivElement>;
  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;
  @ViewChild('historyEl') historyEl!: ElementRef<HTMLDivElement>;
  @ViewChild('oldRef') oldRef!: ElementRef<HTMLElement>;
  @ViewChild('wizardAnchor') wizardAnchor!: ElementRef<HTMLDivElement>;
  @ViewChild('bottomRef') bottomRef!: ElementRef<HTMLDivElement>;

  query = '';
  isListening = false;
  isFocused = false;
  isMobile = false;
  showWizard = false;
  ctaHidden = false;

  loading = signal<boolean>(false);
  history = signal<Bubble[]>([]);

  // dock/fixed heights
  dockH = 86;
  oldH = 92;

  animatedPlaceholder = '';
  private typingTimer?: number;
  private typingIndex = 0;
  private deleting = false;
  private typingDelay = 90;
  private pauseDelay = 1000;
  private typeText = this.DESKTOP_TEXT;

  dismissedOldSchool = false;
  private readonly DISMISS_KEY = 'bd_dismiss_oldschool';

  ngAfterViewInit(): void {
    this.updateViewportFlags();
    this.updateTypeTextForViewport();
    this.updateHeights();

    if (isPlatformBrowser(this._platformId)) this.startTypingLoop();

    if (isPlatformBrowser(this._platformId) && this.historyEl?.nativeElement) {
      this.mo = new MutationObserver(() => this.scrollToBottom());
      this.mo.observe(this.historyEl.nativeElement, { childList: true, subtree: true });

      window.addEventListener('load', () => this.scrollToBottom());
    }

  }

  ngOnDestroy(): void {
    this.stopTypingLoop();
    this.mo?.disconnect();
  }

  @HostListener('window:resize')
  onResize() {
    this.updateViewportFlags();
    this.updateTypeTextForViewport();
    this.updateHeights();
  }

  get placeholderText(): string {
    if (this.isListening) return 'Listening… speak now';
    if (!this.isFocused && !this.query && this.animatedPlaceholder) return this.animatedPlaceholder;
    return this.isMobile ? this.MOBILE_TEXT : this.DESKTOP_TEXT;
  }

  focusSearch(): void {
    this.qInput?.nativeElement?.focus();
  }

  toggleMic(e?: Event): void {
    e?.stopPropagation();
    this.isListening = !this.isListening;
    if (this.isListening) this.focusSearch();
  }

  onKeyDown(e: KeyboardEvent): void {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.onSubmit();
    }
  }

  onSubmit(): void {
    const q = this.query.trim();
    if (!q || this.loading()) return;

    this.pushUser(q);
    this.query = '';
    if (this.qInput?.nativeElement) this.qInput.nativeElement.value = '';
    this.callApi(q);
  }

  private updateTypeTextForViewport(): void {
    const newText = this.isMobile ? this.MOBILE_TEXT : this.DESKTOP_TEXT;
    if (this.typeText === newText) return;

    this.typeText = newText;
    this.typingIndex = 0;
    this.deleting = false;
    this.animatedPlaceholder = '';

    if (!this.isFocused && !(this.query?.length > 0) && !this.isListening && isPlatformBrowser(this._platformId)) {
      this.stopTypingLoop();
      this.startTypingLoop();
    }
    this.cdr.markForCheck();
  }

  onFocus(): void {
    this.isFocused = true;
    this.animatedPlaceholder = '';
    this.cdr.markForCheck();
  }

  onBlur(): void {
    this.isFocused = false;
    if (isPlatformBrowser(this._platformId)) this.startTypingLoop();
  }

  private startTypingLoop(): void {
    this.stopTypingLoop();

    const tick = () => {
      if (this.isFocused || (this.query?.length ?? 0) > 0 || this.isListening) {
        this.animatedPlaceholder = '';
        this.typingTimer = window.setTimeout(tick, this.typingDelay);
        this.cdr.markForCheck();
        return;
      }

      if (!this.deleting) {
        this.typingIndex = Math.min(this.typingIndex + 1, this.typeText.length);
        this.animatedPlaceholder = this.typeText.slice(0, this.typingIndex);

        if (this.typingIndex === this.typeText.length) {
          this.deleting = true;
          this.typingTimer = window.setTimeout(tick, this.pauseDelay);
          this.cdr.markForCheck();
          return;
        }
      } else {
        this.typingIndex = Math.max(this.typingIndex - 1, 0);
        this.animatedPlaceholder = this.typeText.slice(0, this.typingIndex);

        if (this.typingIndex === 0) {
          this.deleting = false;
          this.typingTimer = window.setTimeout(tick, this.pauseDelay);
          this.cdr.markForCheck();
          return;
        }
      }

      this.typingTimer = window.setTimeout(tick, this.typingDelay);
      this.cdr.markForCheck();
    };

    this.typingTimer = window.setTimeout(tick, 300);
  }

  private stopTypingLoop(): void {
    if (this.typingTimer) {
      window.clearTimeout(this.typingTimer);
      this.typingTimer = undefined;
    }
  }

  private updateViewportFlags(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    this._zone.runOutsideAngular(() => {
      const isNowMobile = window.matchMedia('(max-width: 640px)').matches;
      this._zone.run(() => (this.isMobile = isNowMobile));
    });
  }

  private updateHeights(): void {
    const barH = this.barRef?.nativeElement?.offsetHeight;
    if (barH && barH !== this.dockH) { this.dockH = barH; this.cdr.markForCheck(); }

    const o = this.oldRef?.nativeElement?.offsetHeight;
    if (o && o !== this.oldH) { this.oldH = o; this.cdr.markForCheck(); }
  }

  private pushUser(text: string): void {
    this.history.update(h => [...h, { role: 'user', text }]);
    this.loading.set(true);
    this.scrollToBottom();
  }

  private callApi(text: string): void {
    this._chatService.sendMessage(text)
      .pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe({
        next: (res) => {
          this.loading.set(false);
          if (res) {
            this.history.update(h => [...h, { role: 'agent', text: res.message, meta: res }]);
          }
          this.scrollToBottom();
        },
        error: (err) => {
          this.loading.set(false);
          const msg = err?.error?.message ?? err?.message ?? 'Unknown error';
          this.history.update(h => [...h, { role: 'agent', text: `error: ${msg}`, createdAt: new Date() }]);
          this.scrollToBottom();
        }
      });
  }

  private scrollToBottom(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const el = this.bottomRef?.nativeElement;
    if (!el) return;

    queueMicrotask(() => {
      requestAnimationFrame(() => {
        el.scrollIntoView({ behavior: 'smooth', block: 'end', inline: 'nearest' });
      });
    });
  }

  private loadDismissState(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    try {
      this.dismissedOldSchool = localStorage.getItem(this.DISMISS_KEY) === '1';
    } catch { }
  }

  dismissOldSchool(): void {
    this.dismissedOldSchool = true;
    this.cdr.markForCheck();
  }

  revealWizard(): void {
    this.ctaHidden = true;
    this.showWizard = true;
    this.cdr.markForCheck();

    setTimeout(() => {
      const el = this.wizardAnchor?.nativeElement;
      el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 280);
  }

  onWizardSelected(sel: any): void {
    this.router.navigateByUrl('/analysis');
  }

  resetChat(e?: Event): void {
    e?.stopPropagation();

    this.loading.set(false);
    this.isListening = false;
    this.isFocused = false;

    this.query = '';
    if (this.qInput?.nativeElement) this.qInput.nativeElement.value = '';

    this.history.set([]);

    this.showWizard = false;
    this.ctaHidden = false;
    this.dismissedOldSchool = false;

    try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch { }
    this.updateHeights();

    this.cdr.markForCheck();
  }
}