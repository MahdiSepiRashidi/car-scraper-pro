import { CommonModule, NgIf, isPlatformBrowser, DOCUMENT } from '@angular/common';
import { AfterViewInit, Component, ElementRef, HostListener, inject, Inject, OnDestroy, PLATFORM_ID, Renderer2, ViewChild } from '@angular/core';
import { Router, RouterModule } from '@angular/router';
import { Subscription, fromEvent } from 'rxjs';
import { AuthService } from '../../services/auth.service';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [RouterModule, CommonModule, NgIf, MatIconModule],
  templateUrl: './header.component.html',
  styleUrl: './header.component.scss'
})
export class HeaderComponent implements AfterViewInit, OnDestroy {
  @ViewChild('wrap', { static: true }) wrap!: ElementRef<HTMLElement>;

  authService = inject(AuthService)
  menuOpen = false;
  isOpen = false;

  private readonly isBrowser: boolean;
  private subs = new Subscription();

  constructor(
    private router: Router,
    @Inject(PLATFORM_ID) platformId: Object,
    @Inject(DOCUMENT) private doc: Document,
    private renderer: Renderer2
  ) {
    this.isBrowser = isPlatformBrowser(platformId);

    if (this.isBrowser) {
      this.subs.add(
        this.router.events.subscribe(() => {
          this.menuOpen = false;
          this.updateHeaderVar();
        })
      );
    }
  }

  ngAfterViewInit(): void {
    if (!this.isBrowser) return;
    this.updateHeaderVar();
    setTimeout(() => this.updateHeaderVar());
    this.subs.add(fromEvent(window, 'resize').subscribe(() => this.updateHeaderVar()));
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
  }

  toggleAppMenu(event: MouseEvent) {
    event.stopPropagation();
    this.isOpen = !this.isOpen;
  }

  private updateHeaderVar() {
    if (!this.isBrowser) return;
    const el = this.doc.getElementById('site-header');
    const h = el?.offsetHeight ?? 64;
    this.renderer.setStyle(this.doc.documentElement, '--header-h', `${h}px`);
  }

  toggleMenu(): void {
    this.menuOpen = !this.menuOpen;
    if (this.isBrowser) {
      if (this.menuOpen) {
        this.renderer.addClass(this.doc.body, 'lock');
      } else {
        this.renderer.removeClass(this.doc.body, 'lock');
      }
    }
  }

  closeMenu(): void {
    this.menuOpen = false;
    this.isOpen = false;
    if (this.isBrowser) {
      this.renderer.removeClass(this.doc.body, 'lock');
    }
  }

  onBrandClick(event: Event): void {
    this.closeMenu();
    if (!this.isBrowser) return;
    // Even when already on "/", force app-level reset to true landing state.
    window.dispatchEvent(new CustomEvent('bd:go-home'));
  }

  onNavClick(evt: Event): void {
    const el = evt.target as HTMLElement;
    if (el.tagName.toLowerCase() === 'a' || el.closest('a')) this.closeMenu();
  }

  logout(): void {
    this.authService.logout();
  }

  @HostListener('document:keydown.escape')
  onEsc() {
    if (!this.isBrowser) return;
    this.closeMenu();
  }

  @HostListener('document:click', ['$event'])
  onDocClick(event: MouseEvent): void {
    if (!this.isBrowser || !this.isOpen) return;

    const target = event.target as Node | null;
    const inside = !!this.wrap?.nativeElement.contains(target);
    if (!inside) this.closeMenu();
  }
}
