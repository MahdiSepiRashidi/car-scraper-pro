import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SafeSliderComponent } from './safe-slider.component';

describe('SafeSliderComponent', () => {
  let component: SafeSliderComponent;
  let fixture: ComponentFixture<SafeSliderComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SafeSliderComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(SafeSliderComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
