import { Directive, ElementRef, Inject, OnDestroy, OnInit, PLATFORM_ID, Renderer2 } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Directive({
  selector: '[appInView]',
  standalone: true
})
export class InViewDirective implements OnInit, OnDestroy {
  private observer?: IntersectionObserver;
  private isBrowser = false;

  constructor(
    private el: ElementRef<HTMLElement>,
    private renderer: Renderer2,
    @Inject(PLATFORM_ID) platformId: Object
  ) {
    this.isBrowser = isPlatformBrowser(platformId);
  }

  ngOnInit(): void {
    if (!this.isBrowser) return;

    const node = this.el.nativeElement;
    // اگر کلاس reveal روی فرزندهاست، همون‌هارو هدف بگیریم
    const targets: HTMLElement[] = node.classList.contains('reveal')
      ? [node]
      : Array.from(node.querySelectorAll<HTMLElement>('.reveal'));

    if (!targets.length) return;

    this.observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add('in-view');
          this.observer?.unobserve(entry.target); // یکبار انیمیشن
        }
      }
    }, { threshold: 0.16 });

    targets.forEach(t => this.observer!.observe(t));
  }

  ngOnDestroy(): void {
    this.observer?.disconnect();
  }
}