import { Component, inject } from '@angular/core';
import { MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';

@Component({
  selector: 'app-auto-check-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule],
  templateUrl: './auto-check-dialog.component.html',
  styleUrls: ['./auto-check-dialog.component.scss'],
})
export class AutoCheckDialogComponent {
  private dialogRef = inject(MatDialogRef<AutoCheckDialogComponent>);

  navigateToDeals(): void {
    this.dialogRef.close('show_deals');
  }
}
