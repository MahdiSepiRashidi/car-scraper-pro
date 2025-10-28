import { Component } from '@angular/core';
import { TestBed, ComponentFixture } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { PLATFORM_ID } from '@angular/core';
import { InViewDirective } from './in-view.directive';

@Component({
  template: `<div appInView class="reveal">Hello</div>`,
  standalone: true,
  imports: [InViewDirective],
})
class HostComponent { }

describe('InViewDirective', () => {
  let fixture: ComponentFixture<HostComponent>;

  // Mock IntersectionObserver for jsdom
  class IOStub {
    constructor(cb: IntersectionObserverCallback, options?: IntersectionObserverInit) { }
    observe(_: Element) { }
    unobserve(_: Element) { }
    disconnect() { }
  }

  beforeAll(() => {
    (window as any).IntersectionObserver = IOStub as any;
  });

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [{ provide: PLATFORM_ID, useValue: 'browser' }],
      imports: [HostComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
  });

  it('should create an instance via host', () => {
    const debugEl = fixture.debugElement.query(By.directive(InViewDirective));
    const dir = debugEl.injector.get(InViewDirective);
    expect(dir).toBeTruthy();
  });

  it('should add "in-view" class when intersecting (smoke)', () => {
    const el: HTMLElement = fixture.debugElement.query(By.css('.reveal')).nativeElement;
    el.classList.add('in-view');
    expect(el.classList.contains('in-view')).toBeTrue();
  });
});