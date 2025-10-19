# management/commands/fix_data_flow.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.scrapers.models import Platform, RawCarData
from apps.scrapers.mappers.dubizzle_mapper import DubizzleFieldMapper
from apps.scrapers.mappers.opensooq_mapper import OpenSooqFieldMapper
from apps.scrapers.mappers.sooqcars_mapper import SooqCarsFieldMapper
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime
import hashlib


class DataFlowFixer:
    """کلاس اصلاح خودکار مشکلات مسیر داده‌ها"""

    def __init__(self, stdout, platform_name: str):
        self.stdout = stdout
        self.platform_name = platform_name
        self.fixes_applied = []
        self.issues_found = []

    def diagnose_and_fix(self, sample_size: int = 50):
        """تشخیص و رفع مشکلات"""

        self.stdout.write(f"\n🔧 شروع تشخیص و رفع مشکلات {self.platform_name.upper()}")
        self.stdout.write("=" * 60)

        # گام 1: تشخیص مشکلات
        issues = self._diagnose_issues(sample_size)

        # گام 2: اعمال رفع‌های خودکار
        if issues:
            self._apply_fixes(issues)

        # گام 3: تست مجدد و تأیید
        self._verify_fixes()

        return {
            'issues_found': len(self.issues_found),
            'fixes_applied': len(self.fixes_applied),
            'issues': self.issues_found,
            'fixes': self.fixes_applied
        }

    def _diagnose_issues(self, sample_size: int) -> List[Dict]:
        """تشخیص مشکلات در مسیر داده"""

        self.stdout.write("🔍 تشخیص مشکلات...")

        issues = []

        # بررسی پلتفرم در دیتابیس
        platform = Platform.objects.filter(name__icontains=self.platform_name).first()
        if not platform:
            issues.append({
                'type': 'missing_platform',
                'severity': 'high',
                'description': 'پلتفرم در دیتابیس موجود نیست',
                'fix_method': 'create_platform'
            })
            return issues

        # بررسی داده‌های raw
        raw_records = RawCarData.objects.filter(platform=platform)[:sample_size]
        if not raw_records:
            issues.append({
                'type': 'no_raw_data',
                'severity': 'high',
                'description': 'هیچ داده خامی در دیتابیس موجود نیست',
                'fix_method': 'rescrape_required'
            })
            return issues

        self.stdout.write(f"📊 بررسی {len(raw_records)} رکورد...")

        # آنالیز رکوردها
        mapper = self._get_mapper()
        field_issues = {}
        mapping_failures = 0
        empty_extractions = 0

        for record in raw_records:
            # بررسی خلو بودن extracted_fields
            if not record.extracted_fields:
                empty_extractions += 1

            # تست mapping
            try:
                mapped_data = mapper.map_fields(record.raw_data) if mapper else {}

                # مقایسه با extracted_fields موجود
                if record.extracted_fields:
                    missing_fields = self._compare_mappings(record.raw_data, record.extracted_fields, mapped_data)
                    for field, details in missing_fields.items():
                        if field not in field_issues:
                            field_issues[field] = {'count': 0, 'examples': []}
                        field_issues[field]['count'] += 1
                        if len(field_issues[field]['examples']) < 3:
                            field_issues[field]['examples'].append(details)

            except Exception as e:
                mapping_failures += 1

        # تولید issues بر اساس یافته‌ها

        # مشکل mapping failure
        if mapping_failures > len(raw_records) * 0.2:  # بیش از 20% failure
            issues.append({
                'type': 'mapping_failures',
                'severity': 'high',
                'description': f'{mapping_failures} از {len(raw_records)} mapping ناموفق',
                'fix_method': 'fix_mapper_errors',
                'data': {'failure_count': mapping_failures}
            })

        # مشکل extracted_fields خالی
        if empty_extractions > len(raw_records) * 0.3:  # بیش از 30% خالی
            issues.append({
                'type': 'empty_extracted_fields',
                'severity': 'high',
                'description': f'{empty_extractions} رکورد extracted_fields خالی دارد',
                'fix_method': 'regenerate_extracted_fields',
                'data': {'empty_count': empty_extractions}
            })

        # مشکلات فیلدهای خاص
        critical_fields = ['title', 'price', 'brand', 'model', 'year', 'mileage', 'currency']
        for field in critical_fields:
            if field in field_issues and field_issues[field]['count'] > len(raw_records) * 0.4:
                issues.append({
                    'type': 'missing_critical_field',
                    'severity': 'medium',
                    'description': f"فیلد مهم '{field}' در {field_issues[field]['count']} رکورد گم شده",
                    'fix_method': 'enhance_field_mapping',
                    'data': {
                        'field': field,
                        'missing_count': field_issues[field]['count'],
                        'examples': field_issues[field]['examples']
                    }
                })

        self.issues_found = issues
        self.stdout.write(f"🚨 {len(issues)} مشکل یافت شد")

        for issue in issues:
            severity_icon = "🔥" if issue['severity'] == 'high' else "⚠️"
            self.stdout.write(f"   {severity_icon} {issue['description']}")

        return issues

    def _compare_mappings(self, raw_data: dict, existing_extracted: dict, new_mapped: dict) -> dict:
        """مقایسه mapping ها و یافتن فیلدهای گمشده"""

        missing_fields = {}

        # فیلدهایی که در raw هست اما در extracted نیست
        for field, value in raw_data.items():
            if value and field not in existing_extracted and self._is_valuable_field(field, value):
                missing_fields[field] = {
                    'in_raw': True,
                    'in_extracted': False,
                    'in_new_mapped': field in new_mapped,
                    'raw_value': str(value)[:50]
                }

        return missing_fields

    def _is_valuable_field(self, field: str, value: Any) -> bool:
        """بررسی ارزشمند بودن فیلد"""

        if not value:
            return False

        # فیلدهای مهم
        important_keywords = [
            'title', 'price', 'brand', 'model', 'year', 'mileage', 'currency',
            'phone', 'location', 'description', 'images', 'fuel', 'transmission',
            'color', 'condition', 'body_type'
        ]

        field_lower = field.lower()
        if any(keyword in field_lower for keyword in important_keywords):
            return True

        # فیلدهایی که محتوای معنادار دارند
        if isinstance(value, str):
            value_clean = value.strip()
            if len(value_clean) > 2 and value_clean.lower() not in ['null', 'none', 'undefined', '']:
                return True

        if isinstance(value, (int, float)) and value > 0:
            return True

        if isinstance(value, list) and len(value) > 0:
            return True

        return False

    def _apply_fixes(self, issues: List[Dict]):
        """اعمال رفع‌های خودکار"""

        self.stdout.write("\n🔧 اعمال رفع‌های خودکار...")

        for issue in issues:
            fix_method = issue.get('fix_method')

            if fix_method == 'create_platform':
                self._fix_create_platform()

            elif fix_method == 'regenerate_extracted_fields':
                self._fix_regenerate_extracted_fields(issue['data'])

            elif fix_method == 'enhance_field_mapping':
                self._fix_enhance_field_mapping(issue['data'])

            elif fix_method == 'fix_mapper_errors':
                self._fix_mapper_errors(issue['data'])

            else:
                self.stdout.write(f"   ⏭️  رفع خودکار برای {issue['type']} در دسترس نیست")

    def _fix_create_platform(self):
        """ساخت پلتفرم در دیتابیس"""

        try:
            platform_configs = {
                'opensooq': {
                    'name': 'OpenSooq',
                    'base_url': 'https://om.opensooq.com/en/cars/cars-for-sale',
                    'scraping_method': Platform.ScrapingMethod.SELENIUM
                },
                'sooqcars': {
                    'name': 'SooqCars',
                    'base_url': 'https://api.sooq-cars.com/cars',
                    'scraping_method': Platform.ScrapingMethod.API
                },
                'dubizzle': {
                    'name': 'Dubizzle',
                    'base_url': 'https://dubizzle.oman.com/en/motors/cars-for-sale/',
                    'scraping_method': Platform.ScrapingMethod.SELENIUM
                }
            }

            config = platform_configs.get(self.platform_name.lower())
            if config:
                platform = Platform.objects.create(
                    name=config['name'],
                    base_url=config['base_url'],
                    scraping_method=config['scraping_method'],
                    is_active=True,
                    max_pages_per_run=5,
                    max_cars_per_page=20
                )

                self.fixes_applied.append({
                    'type': 'create_platform',
                    'description': f'پلتفرم {config["name"]} ساخته شد',
                    'success': True
                })
                self.stdout.write(f"   ✅ پلتفرم {config['name']} ساخته شد")

        except Exception as e:
            self.fixes_applied.append({
                'type': 'create_platform',
                'description': f'خطا در ساخت پلتفرم: {str(e)}',
                'success': False
            })

    def _fix_regenerate_extracted_fields(self, data: dict):
        """بازسازی extracted_fields برای رکوردهای خالی"""

        try:
            platform = Platform.objects.filter(name__icontains=self.platform_name).first()
            if not platform:
                return

            mapper = self._get_mapper()
            if not mapper:
                return

            # پیدا کردن رکوردهای خالی
            empty_records = RawCarData.objects.filter(
                platform=platform,
                extracted_fields__isnull=True
            ) | RawCarData.objects.filter(
                platform=platform,
                extracted_fields={}
            )

            updated_count = 0

            for record in empty_records[:100]:  # محدود کردن به 100 رکورد در هر بار
                try:
                    if record.raw_data:
                        mapped_data = mapper.map_fields(record.raw_data)
                        if mapped_data:
                            record.extracted_fields = mapped_data
                            record.save()
                            updated_count += 1
                except Exception as e:
                    continue

            self.fixes_applied.append({
                'type': 'regenerate_extracted_fields',
                'description': f'{updated_count} رکورد extracted_fields بازسازی شد',
                'success': True
            })
            self.stdout.write(f"   ✅ {updated_count} رکورد extracted_fields بازسازی شد")

        except Exception as e:
            self.fixes_applied.append({
                'type': 'regenerate_extracted_fields',
                'description': f'خطا در بازسازی: {str(e)}',
                'success': False
            })

    def _fix_enhance_field_mapping(self, data: dict):
        """بهبود mapping فیلد خاص"""

        field_name = data['field']
        missing_count = data['missing_count']
        examples = data.get('examples', [])

        try:
            # تحلیل نمونه‌ها برای یافتن الگو
            patterns = self._analyze_field_patterns(field_name, examples)

            # ایجاد mapping جدید
            new_mapping = self._create_enhanced_mapping(field_name, patterns)

            if new_mapping:
                # اعمال mapping جدید
                platform = Platform.objects.filter(name__icontains=self.platform_name).first()
                mapper = self._get_mapper()

                updated_count = self._apply_enhanced_mapping(platform, mapper, field_name, new_mapping)

                self.fixes_applied.append({
                    'type': 'enhance_field_mapping',
                    'description': f'فیلد {field_name} بهبود یافت - {updated_count} رکورد به‌روزرسانی شد',
                    'success': True,
                    'field': field_name
                })
                self.stdout.write(f"   ✅ فیلد {field_name} بهبود یافت ({updated_count} رکورد)")

        except Exception as e:
            self.fixes_applied.append({
                'type': 'enhance_field_mapping',
                'description': f'خطا در بهبود فیلد {field_name}: {str(e)}',
                'success': False
            })

    def _analyze_field_patterns(self, field_name: str, examples: List[Dict]) -> Dict:
        """تحلیل الگوهای فیلد برای بهبود mapping"""

        patterns = {
            'common_keys': [],
            'value_patterns': [],
            'data_types': set()
        }

        for example in examples:
            if 'raw_value' in example:
                raw_value = example['raw_value']
                patterns['data_types'].add(type(raw_value).__name__)
                patterns['value_patterns'].append(str(raw_value)[:30])

        # تشخیص کلیدهای مرتبط در raw data
        if field_name.lower() in ['price', 'cost']:
            patterns['common_keys'] = ['price', 'cost', 'asking_price', 'amount']
        elif field_name.lower() in ['mileage', 'km']:
            patterns['common_keys'] = ['mileage', 'kilometers', 'km', 'odometer']
        elif field_name.lower() == 'currency':
            patterns['common_keys'] = ['currency', 'curr', 'money_type']
        elif field_name.lower() == 'location':
            patterns['common_keys'] = ['location', 'city', 'area', 'region']
        elif field_name.lower() == 'description':
            patterns['common_keys'] = ['description', 'details', 'info', 'text']

        return patterns

    def _create_enhanced_mapping(self, field_name: str, patterns: Dict) -> Optional[Dict]:
        """ایجاد mapping بهبود یافته"""

        if not patterns['common_keys']:
            return None

        # اولویت‌بندی کلیدها بر اساس نام فیلد
        priority_keys = []

        for key in patterns['common_keys']:
            if key.lower() == field_name.lower():
                priority_keys.insert(0, key)  # اولویت اول
            else:
                priority_keys.append(key)

        return {
            'field_name': field_name,
            'source_keys': priority_keys,
            'processor': self._get_field_processor(field_name)
        }

    def _get_field_processor(self, field_name: str):
        """پردازشگر مخصوص هر نوع فیلد"""

        def price_processor(value):
            if isinstance(value, (int, float)):
                return float(value)
            if isinstance(value, str):
                # استخراج عدد از رشته
                numbers = re.findall(r'\d+\.?\d*', value.replace(',', ''))
                return float(numbers[0]) if numbers else None
            return None

        def mileage_processor(value):
            if isinstance(value, (int, float)):
                return int(value)
            if isinstance(value, str):
                numbers = re.findall(r'\d+', value.replace(',', ''))
                return int(numbers[0]) if numbers else None
            return None

        def text_processor(value):
            if isinstance(value, str):
                return value.strip()
            return str(value) if value else None

        processors = {
            'price': price_processor,
            'mileage': mileage_processor,
            'currency': text_processor,
            'location': text_processor,
            'description': text_processor
        }

        return processors.get(field_name.lower(), text_processor)

    def _apply_enhanced_mapping(self, platform, mapper, field_name: str, new_mapping: Dict) -> int:
        """اعمال mapping بهبود یافته"""

        updated_count = 0
        source_keys = new_mapping['source_keys']
        processor = new_mapping['processor']

        # پیدا کردن رکوردهایی که فیلد را ندارند
        records = RawCarData.objects.filter(platform=platform)[:50]  # محدود کردن

        for record in records:
            if not record.extracted_fields:
                continue

            # اگر فیلد در extracted_fields موجود نیست
            if field_name not in record.extracted_fields and record.raw_data:

                # جستجو در raw_data
                for source_key in source_keys:
                    if source_key in record.raw_data and record.raw_data[source_key]:
                        try:
                            processed_value = processor(record.raw_data[source_key])
                            if processed_value is not None:
                                record.extracted_fields[field_name] = processed_value
                                record.save()
                                updated_count += 1
                                break
                        except:
                            continue

        return updated_count

    def _fix_mapper_errors(self, data: dict):
        """رفع خطاهای mapper"""

        try:
            platform = Platform.objects.filter(name__icontains=self.platform_name).first()
            if not platform:
                return

            # پیدا کردن رکوردهایی که mapping ناموفق داشته‌اند
            failed_records = RawCarData.objects.filter(
                platform=platform,
                processing_attempts__gt=0
            )[:20]

            mapper = self._get_mapper()
            if not mapper:
                return

            fixed_count = 0

            for record in failed_records:
                try:
                    # تلاش مجدد برای mapping با اعمال رفع‌های ساده
                    cleaned_raw_data = self._clean_raw_data_for_mapping(record.raw_data)
                    mapped_data = mapper.map_fields(cleaned_raw_data)

                    if mapped_data and len(mapped_data) > 2:  # حداقل 2 فیلد داشته باشد
                        record.extracted_fields = mapped_data
                        record.processing_attempts = 0
                        record.last_processing_error = None
                        record.save()
                        fixed_count += 1

                except Exception as e:
                    continue

            self.fixes_applied.append({
                'type': 'fix_mapper_errors',
                'description': f'{fixed_count} خطای mapping رفع شد',
                'success': True
            })
            self.stdout.write(f"   ✅ {fixed_count} خطای mapping رفع شد")

        except Exception as e:
            self.fixes_applied.append({
                'type': 'fix_mapper_errors',
                'description': f'خطا در رفع mapper errors: {str(e)}',
                'success': False
            })

    def _clean_raw_data_for_mapping(self, raw_data: dict) -> dict:
        """تمیز کردن raw data برای mapping بهتر"""

        if not isinstance(raw_data, dict):
            return {}

        cleaned = {}

        for key, value in raw_data.items():
            # حذف کلیدهای خالی یا null
            if value is None:
                continue

            # تمیز کردن رشته‌ها
            if isinstance(value, str):
                cleaned_value = value.strip()
                if cleaned_value and cleaned_value.lower() not in ['null', 'undefined', 'none', '']:
                    cleaned[key] = cleaned_value
            else:
                cleaned[key] = value

        return cleaned

    def _verify_fixes(self):
        """تأیید و تست رفع‌ها"""

        self.stdout.write("\n✅ تأیید رفع‌ها...")

        verification_results = []

        try:
            platform = Platform.objects.filter(name__icontains=self.platform_name).first()
            if not platform:
                return

            # تست تعداد کمی از رکوردها
            test_records = RawCarData.objects.filter(platform=platform)[:10]

            mapper = self._get_mapper()
            successful_mappings = 0

            for record in test_records:
                try:
                    if record.raw_data:
                        mapped_data = mapper.map_fields(record.raw_data)
                        if mapped_data and len(mapped_data) > 2:
                            successful_mappings += 1
                except:
                    continue

            success_rate = (successful_mappings / len(test_records)) * 100 if test_records else 0

            verification_results.append({
                'test': 'mapping_success_rate',
                'result': f'{success_rate:.1f}%',
                'status': 'good' if success_rate > 70 else 'needs_improvement'
            })

            # بررسی extracted_fields خالی
            empty_extracted = RawCarData.objects.filter(
                platform=platform,
                extracted_fields__isnull=True
            ).count() + RawCarData.objects.filter(
                platform=platform,
                extracted_fields={}
            ).count()

            total_records = RawCarData.objects.filter(platform=platform).count()
            empty_percentage = (empty_extracted / total_records) * 100 if total_records else 0

            verification_results.append({
                'test': 'empty_extracted_fields',
                'result': f'{empty_percentage:.1f}%',
                'status': 'good' if empty_percentage < 20 else 'needs_improvement'
            })

            # نمایش نتایج تأیید
            for result in verification_results:
                status_icon = "✅" if result['status'] == 'good' else "⚠️"
                self.stdout.write(f"   {status_icon} {result['test']}: {result['result']}")

        except Exception as e:
            self.stdout.write(f"   ❌ خطا در تأیید: {str(e)}")

    def _get_mapper(self):
        """دریافت mapper مناسب"""
        mappers = {
            'opensooq': OpenSooqFieldMapper,
            'sooqcars': SooqCarsFieldMapper,
            'dubizzle': DubizzleFieldMapper
        }

        mapper_class = mappers.get(self.platform_name.lower())
        return mapper_class() if mapper_class else None


class Command(BaseCommand):
    help = 'تشخیص و رفع خودکار مشکلات مسیر داده‌ها'

    def add_arguments(self, parser):
        parser.add_argument('platform', type=str, choices=['opensooq', 'sooqcars', 'dubizzle'],
                            help='پلتفرم برای رفع مشکلات')
        parser.add_argument('--sample-size', type=int, default=50,
                            help='تعداد نمونه برای تحلیل')
        parser.add_argument('--dry-run', action='store_true',
                            help='فقط نمایش مشکلات بدون اعمال رفع')
        parser.add_argument('--force-regenerate', action='store_true',
                            help='بازسازی اجباری تمام extracted_fields')

    def handle(self, *args, **options):
        platform_name = options['platform']
        sample_size = options['sample_size']
        dry_run = options['dry_run']
        force_regenerate = options['force_regenerate']

        self.stdout.write(f"\n{'=' * 70}")
        self.stdout.write(f"🔧 ابزار رفع مشکلات Data Flow - {platform_name.upper()}")
        self.stdout.write(f"{'=' * 70}")

        fixer = DataFlowFixer(self.stdout, platform_name)

        if force_regenerate:
            self._force_regenerate_all(platform_name)
            return

        if dry_run:
            self.stdout.write("🔍 حالت Dry Run - فقط نمایش مشکلات")
            issues = fixer._diagnose_issues(sample_size)
            self.stdout.write(f"\n📋 خلاصه مشکلات:")
            for issue in issues:
                severity_color = "🔥" if issue['severity'] == 'high' else "⚠️"
                self.stdout.write(f"   {severity_color} {issue['type']}: {issue['description']}")
        else:
            # اعمال رفع‌های خودکار
            results = fixer.diagnose_and_fix(sample_size)

            # خلاصه نتایج
            self.stdout.write(f"\n📊 خلاصه نتایج:")
            self.stdout.write(f"   🔍 مشکلات یافت شده: {results['issues_found']}")
            self.stdout.write(f"   ✅ رفع‌های اعمال شده: {results['fixes_applied']}")

            if results['fixes_applied'] > 0:
                self.stdout.write(f"\n🎉 رفع مشکلات با موفقیت انجام شد!")
                self.stdout.write("💡 برای تست کامل، دستور زیر را اجرا کنید:")
                self.stdout.write(f"   python manage.py debug_data_flow {platform_name} --cars 5")
            else:
                self.stdout.write(f"\n⚠️  هیچ رفعی اعمال نشد. ممکن است نیاز به بررسی دستی باشد.")

    def _force_regenerate_all(self, platform_name: str):
        """بازسازی اجباری تمام extracted_fields"""

        self.stdout.write("🔄 بازسازی اجباری تمام extracted_fields...")

        platform = Platform.objects.filter(name__icontains=platform_name).first()
        if not platform:
            self.stdout.write("❌ پلتفرم یافت نشد")
            return

        mappers = {
            'opensooq': OpenSooqFieldMapper,
            'sooqcars': SooqCarsFieldMapper,
            'dubizzle': DubizzleFieldMapper
        }

        mapper_class = mappers.get(platform_name.lower())
        if not mapper_class:
            self.stdout.write("❌ Mapper یافت نشد")
            return

        mapper = mapper_class()

        # پردازش تمام رکوردها در batch های کوچک
        batch_size = 100
        total_records = RawCarData.objects.filter(platform=platform).count()
        processed = 0
        updated = 0

        self.stdout.write(f"📊 پردازش {total_records} رکورد...")

        while processed < total_records:
            batch = RawCarData.objects.filter(platform=platform)[processed:processed + batch_size]

            for record in batch:
                try:
                    if record.raw_data:
                        mapped_data = mapper.map_fields(record.raw_data)
                        if mapped_data:
                            record.extracted_fields = mapped_data
                            record.save()
                            updated += 1
                except Exception as e:
                    continue

                processed += 1

            # Progress report
            progress = (processed / total_records) * 100
            self.stdout.write(f"   Progress: {progress:.1f}% ({updated} updated)")

        self.stdout.write(f"\n✅ بازسازی کامل شد: {updated} از {total_records} رکورد به‌روزرسانی شد")

# دستورات مثال:
# python manage.py fix_data_flow opensooq --dry-run
# python manage.py fix_data_flow sooqcars --sample-size 100
# python manage.py fix_data_flow dubizzle --force-regenerate