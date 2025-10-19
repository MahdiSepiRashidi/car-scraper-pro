# management/commands/analyze_field_mapping.py

from django.core.management.base import BaseCommand
from apps.scrapers.models import RawCarData, Platform
from apps.scrapers.mappers.dubizzle_mapper import DubizzleFieldMapper
from apps.scrapers.mappers.opensooq_mapper import OpenSooqFieldMapper
from apps.scrapers.mappers.sooqcars_mapper import SooqCarsFieldMapper
import json
from collections import defaultdict, Counter
from typing import Dict, List, Any
import re


class FieldMappingAnalyzer:
    """تحلیل‌گر تخصصی برای بررسی عملکرد field mapping"""

    def __init__(self, stdout):
        self.stdout = stdout
        self.analysis_results = {}

    def analyze_platform_mappings(self, platform_name: str, sample_size: int = 20):
        """تحلیل کامل mapping های یک پلتفرم"""

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"🔍 تحلیل Field Mapping - {platform_name.upper()}")
        self.stdout.write(f"{'=' * 60}\n")

        # دریافت نمونه داده‌ها از دیتابیس
        platform = Platform.objects.filter(name__icontains=platform_name).first()
        if not platform:
            self.stdout.write("❌ پلتفرم در دیتابیس یافت نشد")
            return

        raw_records = RawCarData.objects.filter(platform=platform)[:sample_size]
        if not raw_records:
            self.stdout.write("❌ هیچ داده‌ای در دیتابیس یافت نشد")
            return

        self.stdout.write(f"📊 تحلیل {len(raw_records)} رکورد از دیتابیس\n")

        # ساخت mapper
        mapper = self._get_mapper(platform_name)
        if not mapper:
            self.stdout.write("❌ mapper یافت نشد")
            return

        # تحلیل هر رکورد
        results = {
            'total_records': len(raw_records),
            'successful_mappings': 0,
            'failed_mappings': 0,
            'field_analysis': defaultdict(list),
            'mapping_issues': [],
            'raw_fields_frequency': Counter(),
            'mapped_fields_frequency': Counter(),
            'field_loss_analysis': defaultdict(int),
            'value_transformation_analysis': [],
            'data_quality_metrics': {}
        }

        for i, record in enumerate(raw_records, 1):
            self.stdout.write(f"🔄 تحلیل رکورد {i}/{len(raw_records)} (ID: {record.id})")

            try:
                # بررسی raw_data
                if not record.raw_data:
                    results['mapping_issues'].append(f"رکورد {record.id}: raw_data خالی است")
                    continue

                # شمارش فیلدهای raw
                for field in record.raw_data.keys():
                    results['raw_fields_frequency'][field] += 1

                # تست mapping
                try:
                    mapped_data = mapper.map_fields(record.raw_data)
                    results['successful_mappings'] += 1

                    # شمارش فیلدهای mapped
                    for field in mapped_data.keys():
                        results['mapped_fields_frequency'][field] += 1

                    # تحلیل عمق mapping
                    self._analyze_single_mapping(record.raw_data, mapped_data, results, record.id)

                except Exception as mapping_error:
                    results['failed_mappings'] += 1
                    results['mapping_issues'].append(
                        f"رکورد {record.id}: خطا در mapping - {str(mapping_error)[:100]}"
                    )

                # مقایسه با extracted_fields موجود در دیتابیس
                if record.extracted_fields:
                    self._compare_with_existing_extracted(
                        record.raw_data, record.extracted_fields, mapped_data, results, record.id
                    )

            except Exception as e:
                results['mapping_issues'].append(f"رکورد {record.id}: خطای کلی - {str(e)[:100]}")

        # محاسبه metrics نهایی
        self._calculate_final_metrics(results)

        # نمایش نتایج
        self._display_analysis_results(results, platform_name)

        return results

    def _get_mapper(self, platform_name: str):
        """دریافت mapper مناسب"""
        mappers = {
            'opensooq': OpenSooqFieldMapper,
            'sooqcars': SooqCarsFieldMapper,
            'dubizzle': DubizzleFieldMapper
        }

        mapper_class = mappers.get(platform_name.lower())
        return mapper_class() if mapper_class else None

    def _analyze_single_mapping(self, raw_data: dict, mapped_data: dict, results: dict, record_id: int):
        """تحلیل عمیق یک mapping"""

        # تحلیل فیلدهای گمشده
        for raw_field, raw_value in raw_data.items():
            if raw_value and raw_field not in mapped_data:
                results['field_loss_analysis'][raw_field] += 1

                # اگر فیلد مهم باشد، جزئیات بیشتر بده
                if self._is_important_field(raw_field):
                    results['mapping_issues'].append(
                        f"رکورد {record_id}: فیلد مهم '{raw_field}' گم شده - مقدار: {str(raw_value)[:50]}"
                    )

        # تحلیل تبدیل مقادیر
        for field in raw_data:
            if field in mapped_data:
                raw_val = raw_data[field]
                mapped_val = mapped_data[field]

                if str(raw_val) != str(mapped_val):
                    transformation = {
                        'record_id': record_id,
                        'field': field,
                        'raw_value': str(raw_val)[:30],
                        'mapped_value': str(mapped_val)[:30],
                        'transformation_type': self._classify_transformation(raw_val, mapped_val)
                    }
                    results['value_transformation_analysis'].append(transformation)

    def _compare_with_existing_extracted(self, raw_data: dict, existing_extracted: dict,
                                         new_mapped: dict, results: dict, record_id: int):
        """مقایسه mapping جدید با extracted_fields موجود در دیتابیس"""

        # فیلدهایی که در دیتابیس هست اما در mapping جدید نیست
        missing_in_new = set(existing_extracted.keys()) - set(new_mapped.keys())
        if missing_in_new:
            results['mapping_issues'].append(
                f"رکورد {record_id}: فیلدهای موجود در DB اما نه در mapping جدید: {list(missing_in_new)}"
            )

        # فیلدهای جدید که در mapping جدید اضافه شده
        new_fields = set(new_mapped.keys()) - set(existing_extracted.keys())
        if new_fields:
            results['field_analysis']['newly_mapped_fields'].extend(list(new_fields))

    def _is_important_field(self, field_name: str) -> bool:
        """تشخیص فیلدهای مهم"""
        important_keywords = [
            'title', 'price', 'brand', 'model', 'year', 'mileage', 'currency',
            'phone', 'location', 'description', 'images', 'fuel', 'transmission'
        ]

        field_lower = field_name.lower()
        return any(keyword in field_lower for keyword in important_keywords)

    def _classify_transformation(self, raw_val: Any, mapped_val: Any) -> str:
        """طبقه‌بندی نوع تبدیل مقدار"""

        if type(raw_val) != type(mapped_val):
            return f"type_change_{type(raw_val).__name__}_to_{type(mapped_val).__name__}"

        raw_str = str(raw_val)
        mapped_str = str(mapped_val)

        if len(raw_str) > len(mapped_str) * 2:
            return "significant_truncation"
        elif len(mapped_str) > len(raw_str) * 2:
            return "significant_expansion"
        elif raw_str.lower() != mapped_str.lower():
            return "case_or_format_change"
        else:
            return "minor_change"

    def _calculate_final_metrics(self, results: dict):
        """محاسبه metrics نهایی"""

        total = results['total_records']
        if total == 0:
            return

        # نرخ موفقیت mapping
        success_rate = (results['successful_mappings'] / total) * 100

        # تحلیل پوشش فیلدها
        total_raw_fields = sum(results['raw_fields_frequency'].values())
        total_mapped_fields = sum(results['mapped_fields_frequency'].values())
        field_retention_rate = (total_mapped_fields / total_raw_fields) * 100 if total_raw_fields > 0 else 0

        # فیلدهای پرتکرار که گم شده‌اند
        frequent_lost_fields = []
        for field, loss_count in results['field_loss_analysis'].items():
            loss_percentage = (loss_count / results['raw_fields_frequency'][field]) * 100
            if loss_percentage > 50 and results['raw_fields_frequency'][field] >= 3:
                frequent_lost_fields.append({
                    'field': field,
                    'loss_percentage': round(loss_percentage, 1),
                    'occurrences': results['raw_fields_frequency'][field],
                    'losses': loss_count
                })

        results['data_quality_metrics'] = {
            'mapping_success_rate': round(success_rate, 1),
            'field_retention_rate': round(field_retention_rate, 1),
            'total_raw_fields_found': len(results['raw_fields_frequency']),
            'total_mapped_fields_produced': len(results['mapped_fields_frequency']),
            'frequent_lost_fields': frequent_lost_fields,
            'transformation_count': len(results['value_transformation_analysis']),
            'critical_issues_count': len([issue for issue in results['mapping_issues']
                                          if 'فیلد مهم' in issue])
        }

    def _display_analysis_results(self, results: dict, platform_name: str):
        """نمایش نتایج تحلیل"""

        metrics = results['data_quality_metrics']

        self.stdout.write(f"\n📈 نتایج تحلیل {platform_name.upper()}")
        self.stdout.write("=" * 50)

        # نمایش metrics اصلی
        self.stdout.write(f"✅ نرخ موفقیت Mapping: {metrics['mapping_success_rate']}%")
        self.stdout.write(f"📊 نرخ حفظ فیلدها: {metrics['field_retention_rate']}%")
        self.stdout.write(f"🔢 کل فیلدهای Raw: {metrics['total_raw_fields_found']}")
        self.stdout.write(f"🎯 کل فیلدهای Mapped: {metrics['total_mapped_fields_produced']}")
        self.stdout.write(f"⚠️  تعداد مسائل حساس: {metrics['critical_issues_count']}")

        # فیلدهای پرتکرار Raw
        self.stdout.write(f"\n📋 10 فیلد پرتکرار در Raw Data:")
        for field, count in results['raw_fields_frequency'].most_common(10):
            percentage = (count / results['total_records']) * 100
            self.stdout.write(f"   {field}: {count} بار ({percentage:.1f}%)")

        # فیلدهای پرتکرار Mapped
        self.stdout.write(f"\n🎯 10 فیلد پرتکرار در Mapped Data:")
        for field, count in results['mapped_fields_frequency'].most_common(10):
            percentage = (count / results['successful_mappings']) * 100 if results['successful_mappings'] > 0 else 0
            self.stdout.write(f"   {field}: {count} بار ({percentage:.1f}%)")

        # فیلدهای گمشده پرتکرار
        if metrics['frequent_lost_fields']:
            self.stdout.write(f"\n❌ فیلدهای مهم گمشده:")
            for lost_field in metrics['frequent_lost_fields'][:10]:
                self.stdout.write(
                    f"   {lost_field['field']}: {lost_field['loss_percentage']}% از {lost_field['occurrences']} مورد")

        # نمونه تبدیلات مقادیر
        if results['value_transformation_analysis']:
            self.stdout.write(f"\n🔄 نمونه تبدیلات مقادیر:")
            for trans in results['value_transformation_analysis'][:5]:
                self.stdout.write(
                    f"   رکورد {trans['record_id']} - {trans['field']}: '{trans['raw_value']}' → '{trans['mapped_value']}'")
                self.stdout.write(f"      نوع تبدیل: {trans['transformation_type']}")

        # مسائل مهم
        if results['mapping_issues']:
            self.stdout.write(f"\n⚠️  مسائل مهم (5 تای اول):")
            for issue in results['mapping_issues'][:5]:
                self.stdout.write(f"   • {issue}")

        # پیشنهادات
        self._generate_recommendations(results, platform_name)

    def _generate_recommendations(self, results: dict, platform_name: str):
        """تولید پیشنهادات بهبود"""

        self.stdout.write(f"\n💡 پیشنهادات بهبود:")
        recommendations = []

        metrics = results['data_quality_metrics']

        # بررسی نرخ موفقیت
        if metrics['mapping_success_rate'] < 80:
            recommendations.append(
                f"نرخ موفقیت mapping تنها {metrics['mapping_success_rate']}% است - بررسی خطاهای mapping ضروری"
            )

        # بررسی نرخ حفظ فیلدها
        if metrics['field_retention_rate'] < 60:
            recommendations.append(
                f"تنها {metrics['field_retention_rate']}% فیلدها حفظ می‌شوند - بهبود field mappings لازم"
            )

        # بررسی فیلدهای گمشده مهم
        if metrics['frequent_lost_fields']:
            lost_fields_names = [f['field'] for f in metrics['frequent_lost_fields'][:3]]
            recommendations.append(
                f"فیلدهای مهم گمشده: {', '.join(lost_fields_names)} - اضافه کردن به mapper"
            )

        # بررسی تبدیلات مشکوک
        suspicious_transformations = [
            t for t in results['value_transformation_analysis']
            if t['transformation_type'] in ['significant_truncation', 'type_change']
        ]
        if suspicious_transformations:
            recommendations.append(
                f"{len(suspicious_transformations)} تبدیل مشکوک یافت شد - بررسی منطق mapping"
            )

        # پیشنهادات خاص پلتفرم
        platform_specific = self._get_platform_specific_recommendations(platform_name, results)
        recommendations.extend(platform_specific)

        for i, rec in enumerate(recommendations, 1):
            self.stdout.write(f"   {i}. {rec}")

        if not recommendations:
            self.stdout.write("   🎉 عملکرد mapping در وضعیت مطلوبی است!")

    def _get_platform_specific_recommendations(self, platform_name: str, results: dict) -> List[str]:
        """پیشنهادات خاص هر پلتفرم"""

        recommendations = []
        raw_fields = set(results['raw_fields_frequency'].keys())
        mapped_fields = set(results['mapped_fields_frequency'].keys())

        # پیشنهادات خاص OpenSooq
        if platform_name.lower() == 'opensooq':
            if 'mileage' in raw_fields and 'mileage' not in mapped_fields:
                recommendations.append("فیلد mileage در OpenSooq موجود است اما map نمی‌شود")
            if 'description' in raw_fields and 'description' not in mapped_fields:
                recommendations.append("توضیحات عربی OpenSooq باید پردازش شود")

        # پیشنهادات خاص SooqCars
        elif platform_name.lower() == 'sooqcars':
            if 'images' in raw_fields and 'images' not in mapped_fields:
                recommendations.append("آرایه تصاویر SooqCars باید به درستی پردازش شود")
            if 'phone_number' in raw_fields and 'phone_number' not in mapped_fields:
                recommendations.append("شماره تلفن SooqCars باید فرمت‌بندی شود")

        # پیشنهادات خاص Dubizzle
        elif platform_name.lower() == 'dubizzle':
            if 'json_ld' in raw_fields and len(mapped_fields) < 8:
                recommendations.append("داده‌های JSON-LD Dubizzle به طور کامل استفاده نمی‌شوند")

        return recommendations


class Command(BaseCommand):
    help = 'تحلیل تخصصی عملکرد Field Mapping'

    def add_arguments(self, parser):
        parser.add_argument('platform', type=str, choices=['opensooq', 'sooqcars', 'dubizzle'],
                            help='پلتفرم برای تحلیل')
        parser.add_argument('--sample-size', type=int, default=20,
                            help='تعداد نمونه برای تحلیل')
        parser.add_argument('--export-json', action='store_true',
                            help='صادرات نتایج به فایل JSON')
        parser.add_argument('--compare-all', action='store_true',
                            help='مقایسه همه پلتفرم‌ها')

    def handle(self, *args, **options):
        platform_name = options['platform']
        sample_size = options['sample_size']
        export_json = options['export_json']
        compare_all = options['compare_all']

        analyzer = FieldMappingAnalyzer(self.stdout)

        if compare_all:
            # تحلیل همه پلتفرم‌ها
            all_results = {}
            platforms = ['opensooq', 'sooqcars', 'dubizzle']

            for platform in platforms:
                self.stdout.write(f"\n🔄 در حال تحلیل {platform}...")
                try:
                    results = analyzer.analyze_platform_mappings(platform, sample_size)
                    if results:
                        all_results[platform] = results
                except Exception as e:
                    self.stdout.write(f"❌ خطا در تحلیل {platform}: {str(e)}")

            # مقایسه نتایج
            if len(all_results) > 1:
                self._compare_platforms(all_results)

            if export_json and all_results:
                self._export_results(all_results, 'all_platforms')

        else:
            # تحلیل یک پلتفرم
            results = analyzer.analyze_platform_mappings(platform_name, sample_size)

            if export_json and results:
                self._export_results({platform_name: results}, platform_name)

    def _compare_platforms(self, all_results: dict):
        """مقایسه نتایج همه پلتفرم‌ها"""

        self.stdout.write(f"\n{'=' * 80}")
        self.stdout.write("📊 مقایسه کلی پلتفرم‌ها")
        self.stdout.write(f"{'=' * 80}")

        comparison_table = []
        for platform, results in all_results.items():
            metrics = results['data_quality_metrics']
            comparison_table.append({
                'platform': platform.upper(),
                'mapping_success': f"{metrics['mapping_success_rate']}%",
                'field_retention': f"{metrics['field_retention_rate']}%",
                'raw_fields': metrics['total_raw_fields_found'],
                'mapped_fields': metrics['total_mapped_fields_produced'],
                'critical_issues': metrics['critical_issues_count']
            })

        # نمایش جدول مقایسه
        headers = ['Platform', 'Mapping Success', 'Field Retention', 'Raw Fields', 'Mapped Fields', 'Issues']

        self.stdout.write(f"{'Platform':<12} {'Success':<10} {'Retention':<12} {'Raw':<8} {'Mapped':<8} {'Issues':<8}")
        self.stdout.write("-" * 70)

        for row in comparison_table:
            self.stdout.write(
                f"{row['platform']:<12} {row['mapping_success']:<10} {row['field_retention']:<12} "
                f"{row['raw_fields']:<8} {row['mapped_fields']:<8} {row['critical_issues']:<8}"
            )

        # بهترین و بدترین عملکرد
        best_mapping = max(all_results.items(), key=lambda x: x[1]['data_quality_metrics']['mapping_success_rate'])
        best_retention = max(all_results.items(), key=lambda x: x[1]['data_quality_metrics']['field_retention_rate'])

        self.stdout.write(
            f"\n🏆 بهترین نرخ موفقیت Mapping: {best_mapping[0].upper()} ({best_mapping[1]['data_quality_metrics']['mapping_success_rate']}%)")
        self.stdout.write(
            f"🏆 بهترین نرخ حفظ فیلدها: {best_retention[0].upper()} ({best_retention[1]['data_quality_metrics']['field_retention_rate']}%)")

        # مشکلات مشترک
        common_issues = self._find_common_issues(all_results)
        if common_issues:
            self.stdout.write(f"\n⚠️  مشکلات مشترک:")
            for issue in common_issues[:5]:
                self.stdout.write(f"   • {issue}")

    def _find_common_issues(self, all_results: dict) -> List[str]:
        """یافتن مشکلات مشترک در همه پلتفرم‌ها"""

        common_issues = []

        # بررسی فیلدهای مشترک گمشده
        all_lost_fields = {}
        for platform, results in all_results.items():
            for lost_field in results['data_quality_metrics']['frequent_lost_fields']:
                field_name = lost_field['field']
                if field_name not in all_lost_fields:
                    all_lost_fields[field_name] = []
                all_lost_fields[field_name].append(platform)

        for field, platforms in all_lost_fields.items():
            if len(platforms) >= 2:  # حداقل در 2 پلتفرم مشکل داشته باشد
                common_issues.append(f"فیلد '{field}' در {len(platforms)} پلتفرم گم می‌شود: {', '.join(platforms)}")

        # بررسی نرخ‌های پایین مشترک
        low_success_platforms = [p for p, r in all_results.items()
                                 if r['data_quality_metrics']['mapping_success_rate'] < 80]
        if len(low_success_platforms) >= 2:
            common_issues.append(f"نرخ موفقیت mapping در {len(low_success_platforms)} پلتفرم پایین است")

        return common_issues

    def _export_results(self, results: dict, filename_prefix: str):
        """صادرات نتایج به فایل JSON"""

        import json
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"field_mapping_analysis_{filename_prefix}_{timestamp}.json"

        try:
            # تبدیل Counter objects به dict برای JSON
            export_data = {}
            for platform, platform_results in results.items():
                export_platform_data = platform_results.copy()
                export_platform_data['raw_fields_frequency'] = dict(platform_results['raw_fields_frequency'])
                export_platform_data['mapped_fields_frequency'] = dict(platform_results['mapped_fields_frequency'])
                export_platform_data['field_loss_analysis'] = dict(platform_results['field_loss_analysis'])
                export_data[platform] = export_platform_data

            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2, default=str)

            self.stdout.write(f"\n💾 نتایج در فایل {filename} صادر شد")

        except Exception as e:
            self.stdout.write(f"❌ خطا در صادرات: {str(e)}")

# دستورات اجرا:
# python manage.py analyze_field_mapping opensooq --sample-size 30
# python manage.py analyze_field_mapping sooqcars --export-json
# python manage.py analyze_field_mapping dubizzle --compare-all