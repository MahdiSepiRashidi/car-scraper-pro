import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CarWizardComponent } from './car-wizard.component';

describe('CarWizardComponent', () => {
  let component: CarWizardComponent;
  let fixture: ComponentFixture<CarWizardComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CarWizardComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(CarWizardComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
