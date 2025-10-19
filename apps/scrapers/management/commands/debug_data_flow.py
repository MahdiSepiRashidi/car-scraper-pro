# management/commands/debug_data_flow.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.scrapers.models import Platform, RawCarData
from apps.scrapers.services import DubizzleScraper, OpenSooqScraper, SooqCarsScraper
from apps.scrapers.mappers.dubizzle_mapper import DubizzleFieldMapper
from apps.scrapers.mappers.opensooq_mapper import OpenSooqFieldMapper
from apps.scrapers.mappers.sooqcars_mapper import SooqCarsFieldMapper
import json
import logging
import sys
from datetime import datetime
from typing import Dict, Any, List
import hashlib
import traceback


class DataFlowDebugger:
    def __init__(self, stdout):
        self.stdout = stdout
        self.debug_log = []
        self.step_number = 1

    def log(self, message: str, level: str = "INFO", data: Any = None):
        """کل مسیر رو لاگ می‌کنه"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        full_message = f"[{timestamp}] [{level}] Step {self.step_number}: {message}"

        self.stdout.write(full_message)

        log_entry = {
            'step': self.step_number,
            'timestamp': timestamp,
            'level': level,
            'message': message,
            'data': data
        }
        self.debug_log.append(log_entry)

        if data:
            if isinstance(data, dict):
                self._pretty_print_dict(data, indent=4)
            elif isinstance(data, list):
                self.stdout.write(f"    List with {len(data)} items")
                for i, item in enumerate(data[:3]):  # نمایش سه تای اول
                    self.stdout.write(f"    [{i}]: {str(item)[:100]}")
                if len(data) > 3:
                    self.stdout.write(f"    ... and {len(data) - 3} more items")
            else:
                self.stdout.write(f"    Data: {str(data)[:200]}")

        self.step_number += 1

    def _pretty_print_dict(self, data: dict, indent: int = 4):
        """dictionary رو زیبا چاپ می‌کنه"""
        spaces = " " * indent
        for key, value in data.items():
            if isinstance(value, dict):
                self.stdout.write(f"{spaces}{key}: (dict with {len(value)} keys)")
                if len(value) <= 5:  # فقط dict های کوچک رو کامل نمایش بده
                    self._pretty_print_dict(value, indent + 2)
            elif isinstance(value, list):
                self.stdout.write(f"{spaces}{key}: (list with {len(value)} items)")
                if len(value) <= 3 and value:
                    for i, item in enumerate(value):
                        self.stdout.write(f"{spaces}  [{i}]: {str(item)[:80]}")
            else:
                str_value = str(value)[:100]
                if len(str(value)) > 100:
                    str_value += "..."
                self.stdout.write(f"{spaces}{key}: {str_value}")


class Command(BaseCommand):
    help = 'تحلیل کامل مسیر داده‌ها از اسکرپ تا ذخیره'

    def add_arguments(self, parser):
        parser.add_argument('platform', type=str, choices=['opensooq', 'sooqcars', 'dubizzle'],
                            help='پلتفرم برای تست')
        parser.add_argument('--cars', type=int, default=1, help='تعداد ماشین برای تست')
        parser.add_argument('--save-log', action='store_true', help='ذخیره لاگ در فایل')
        parser.add_argument('--compare-existing', action='store_true',
                            help='مقایسه با داده‌های موجود در دیتابیس')

    def handle(self, *args, **options):
        platform_name = options['platform']
        cars_to_test = options['cars']
        save_log = options['save_log']
        compare_existing = options['compare_existing']

        self.debugger = DataFlowDebugger(self.stdout)

        self.stdout.write(f"\n{'=' * 80}")
        self.stdout.write(f"🔍 تحلیل کامل مسیر داده‌ها - {platform_name.upper()}")
        self.stdout.write(f"{'=' * 80}\n")

        try:
            # مرحله 1: بررسی platform و mapper ها
            self._analyze_platform_setup(platform_name)

            # مرحله 2: ساخت و تست اسکرپر
            scraper = self._create_and_test_scraper(platform_name)

            # مرحله 3: استخراج داده خام
            raw_cars_data = self._extract_raw_data(scraper, cars_to_test)

            # مرحله 4: تحلیل mapper ها
            mapper = self._analyze_mapper(platform_name)

            # مرحله 5: تست mapping برای هر ماشین
            for i, raw_data in enumerate(raw_cars_data):
                self.debugger.log(f"🚗 تحلیل ماشین {i + 1}/{len(raw_cars_data)}", "INFO")
                self._analyze_single_car_flow(raw_data, mapper, platform_name, i + 1)

            # مرحله 6: مقایسه با داده‌های موجود (اگر خواسته شده)
            if compare_existing:
                self._compare_with_existing_data(platform_name)

            # مرحله 7: خلاصه و نتیجه‌گیری
            self._final_analysis()

            # ذخیره لاگ (اگر خواسته شده)
            if save_log:
                self._save_debug_log(platform_name)

        except Exception as e:
            self.debugger.log(f"خطای کلی در تحلیل: {str(e)}", "ERROR", str(e))
        finally:
            if 'scraper' in locals():
                scraper.cleanup()

    def _analyze_platform_setup(self, platform_name: str):
        """بررسی تنظیمات پلتفرم"""
        self.debugger.log("🔧 بررسی تنظیمات پلتفرم", "INFO")

        try:
            platform = Platform.objects.filter(name__icontains=platform_name).first()
            if platform:
                platform_data = {
                    'name': platform.name,
                    'base_url': platform.base_url,
                    'scraping_method': platform.scraping_method,
                    'is_active': platform.is_active,
                    'max_pages_per_run': platform.max_pages_per_run,
                    'max_cars_per_page': platform.max_cars_per_page
                }
                self.debugger.log("پلتفرم در دیتابیس پیدا شد", "SUCCESS", platform_data)
            else:
                self.debugger.log("پلتفرم در دیتابیس پیدا نشد - خودکار ساخته می‌شود", "WARNING")

        except Exception as e:
            self.debugger.log(f"خطا در بررسی پلتفرم: {str(e)}", "ERROR")

    def _create_and_test_scraper(self, platform_name: str):
        """ساخت و تست اسکرپر"""
        self.debugger.log("🤖 ساخت و راه‌اندازی اسکرپر", "INFO")

        try:
            scraper_configs = {
                'opensooq': {
                    'platform_name': 'OpenSooq',
                    'base_url': 'https://om.opensooq.com/en/cars/cars-for-sale',
                    'max_pages': 1,
                    'max_cars_per_page': 3
                },
                'sooqcars': {
                    'platform_name': 'SooqCars',
                    'base_url': 'https://api.sooq-cars.com/cars',
                    'max_pages': 1,
                    'max_cars_per_page': 3
                },
                'dubizzle': {
                    'platform_name': 'Dubizzle',
                    'base_url': 'https://dubizzle.oman.com/en/motors/cars-for-sale/',
                    'max_pages': 1,
                    'max_cars_per_page': 3
                }
            }

            from apps.scrapers.services.base_scraper import ScrapingConfig
            config = ScrapingConfig(**scraper_configs[platform_name])

            scraper_classes = {
                'opensooq': OpenSooqScraper,
                'sooqcars': SooqCarsScraper,
                'dubizzle': DubizzleScraper
            }

            scraper = scraper_classes[platform_name](config)
            self.debugger.log(f"اسکرپر {platform_name} ساخته شد", "SUCCESS", {
                'class': scraper.__class__.__name__,
                'config': config.__dict__
            })

            # راه‌اندازی اسکرپر
            scraper.initialize()
            self.debugger.log("اسکرپر با موفقیت راه‌اندازی شد", "SUCCESS")

            return scraper

        except Exception as e:
            self.debugger.log(f"خطا در ساخت اسکرپر: {str(e)}", "ERROR", str(e))
            raise

    def _extract_raw_data(self, scraper, cars_to_test: int):
        """استخراج داده خام از اسکرپر"""
        self.debugger.log(f"📡 استخراج {cars_to_test} ماشین از پلتفرم", "INFO")

        try:
            # استخراج URLها
            self.debugger.log("استخراج لیست URL ها", "INFO")
            listing_urls = scraper.extract_listing_urls(1)
            self.debugger.log(f"تعداد URL های پیدا شده: {len(listing_urls)}", "SUCCESS", listing_urls[:5])

            if not listing_urls:
                self.debugger.log("هیچ URL ای پیدا نشد!", "ERROR")
                return []

            # استخراج داده خام برای هر ماشین
            raw_cars_data = []
            for i, url in enumerate(listing_urls[:cars_to_test]):
                self.debugger.log(f"استخراج داده ماشین {i + 1}: {url}", "INFO")

                try:
                    car_data = scraper.extract_car_data(url)
                    if car_data:
                        raw_cars_data.append(car_data)
                        self.debugger.log(f"داده ماشین {i + 1} استخراج شد", "SUCCESS", {
                            'url': url,
                            'fields_count': len(car_data),
                            'main_fields': {k: v for k, v in list(car_data.items())[:5]}
                        })
                    else:
                        self.debugger.log(f"استخراج داده ماشین {i + 1} ناموفق", "WARNING")

                except Exception as e:
                    self.debugger.log(f"خطا در استخراج ماشین {i + 1}: {str(e)}", "ERROR")

            return raw_cars_data

        except Exception as e:
            self.debugger.log(f"خطا در استخراج داده خام: {str(e)}", "ERROR")
            return []

    def _analyze_mapper(self, platform_name: str):
        """تحلیل mapper پلتفرم"""
        self.debugger.log("🗺️ تحلیل Mapper پلتفرم", "INFO")

        try:
            mapper_classes = {
                'opensooq': OpenSooqFieldMapper,
                'sooqcars': SooqCarsFieldMapper,
                'dubizzle': DubizzleFieldMapper
            }

            mapper = mapper_classes[platform_name]()

            # بررسی قابلیت‌های mapper
            capabilities = {
                'class_name': mapper.__class__.__name__,
                'has_field_mappings': hasattr(mapper, 'field_mappings'),
                'has_map_fields': hasattr(mapper, 'map_fields'),
                'has_brand_patterns': hasattr(mapper, 'brand_patterns') or hasattr(mapper, 'common_brands')
            }

            if hasattr(mapper, 'get_mapping_stats'):
                try:
                    stats = mapper.get_mapping_stats()
                    capabilities.update(stats)
                except:
                    pass

            self.debugger.log("قابلیت‌های Mapper", "SUCCESS", capabilities)

            # بررسی field_mappings اگر وجود دارد
            if hasattr(mapper, 'field_mappings'):
                field_mappings_sample = dict(list(mapper.field_mappings.items())[:10])
                self.debugger.log("نمونه Field Mappings", "INFO", field_mappings_sample)

            return mapper

        except Exception as e:
            self.debugger.log(f"خطا در ساخت mapper: {str(e)}", "ERROR")
            raise

    def _analyze_single_car_flow(self, raw_data: dict, mapper, platform_name: str, car_num: int):
        """تحلیل کامل مسیر یک ماشین"""
        self.debugger.log(f"--- شروع تحلیل ماشین {car_num} ---", "INFO")

        # مرحله 1: بررسی داده خام
        self._analyze_raw_data_structure(raw_data, car_num)

        # مرحله 2: تست mapping
        mapped_data = self._test_mapping_process(raw_data, mapper, car_num)

        # مرحله 3: مقایسه قبل و بعد mapping
        self._compare_raw_vs_mapped(raw_data, mapped_data, car_num)

        # مرحله 4: شبیه‌سازی ذخیره در دیتابیس
        self._simulate_database_save(raw_data, mapped_data, platform_name, car_num)

        self.debugger.log(f"--- پایان تحلیل ماشین {car_num} ---", "INFO")

    def _analyze_raw_data_structure(self, raw_data: dict, car_num: int):
        """تحلیل ساختار داده خام"""
        self.debugger.log(f"📊 تحلیل ساختار داده خام ماشین {car_num}", "INFO")

        try:
            analysis = {
                'total_fields': len(raw_data),
                'field_types': {},
                'important_fields_present': {},
                'data_size_bytes': len(json.dumps(raw_data).encode('utf-8'))
            }

            # تحلیل نوع داده‌ها
            for key, value in raw_data.items():
                analysis['field_types'][key] = type(value).__name__

            # بررسی وجود فیلدهای مهم
            important_fields = ['title', 'price', 'brand', 'model', 'year', 'mileage',
                                'currency', 'location', 'phone_number', 'images']

            for field in important_fields:
                analysis['important_fields_present'][field] = field in raw_data and raw_data[field] is not None

            self.debugger.log("تحلیل داده خام", "SUCCESS", analysis)

            # نمایش فیلدهای موجود با نمونه مقادیر
            sample_fields = {}
            for key, value in list(raw_data.items())[:10]:
                if isinstance(value, (str, int, float)):
                    sample_fields[key] = str(value)[:50]
                elif isinstance(value, list):
                    sample_fields[key] = f"List[{len(value)}]"
                elif isinstance(value, dict):
                    sample_fields[key] = f"Dict[{len(value)}]"
                else:
                    sample_fields[key] = type(value).__name__

            self.debugger.log("نمونه فیلدها", "INFO", sample_fields)

        except Exception as e:
            self.debugger.log(f"خطا در تحلیل ساختار: {str(e)}", "ERROR")

    def _test_mapping_process(self, raw_data: dict, mapper, car_num: int):
        """تست فرآیند mapping"""
        self.debugger.log(f"🔄 تست فرآیند Mapping ماشین {car_num}", "INFO")

        try:
            # تست mapping
            start_time = datetime.now()
            mapped_data = mapper.map_fields(raw_data)
            end_time = datetime.now()

            mapping_stats = {
                'mapping_duration_ms': (end_time - start_time).total_seconds() * 1000,
                'input_fields': len(raw_data),
                'output_fields': len(mapped_data),
                'mapping_success': isinstance(mapped_data, dict) and len(mapped_data) > 0,
                'has_errors': 'mapping_errors' in mapped_data
            }

            if 'mapping_errors' in mapped_data:
                mapping_stats['errors'] = mapped_data['mapping_errors']

            self.debugger.log("نتیجه Mapping", "SUCCESS", mapping_stats)
            self.debugger.log("فیلدهای نهایی", "INFO", {
                'mapped_fields': list(mapped_data.keys()),
                'sample_values': {k: str(v)[:50] for k, v in list(mapped_data.items())[:8]}
            })

            return mapped_data

        except Exception as e:
            self.debugger.log(f"خطا در mapping: {str(e)}", "ERROR")
            return {}

    def _compare_raw_vs_mapped(self, raw_data: dict, mapped_data: dict, car_num: int):
        """مقایسه داده خام با mapped"""
        self.debugger.log(f"⚖️ مقایسه Raw vs Mapped - ماشین {car_num}", "INFO")

        try:
            comparison = {
                'fields_preserved': 0,
                'fields_lost': [],
                'fields_added': [],
                'fields_transformed': [],
                'data_completeness': 0
            }

            # فیلدهای حفظ شده
            for key in raw_data.keys():
                if key in mapped_data:
                    comparison['fields_preserved'] += 1
                    # بررسی تغییر مقدار
                    if str(raw_data[key]) != str(mapped_data[key]):
                        comparison['fields_transformed'].append({
                            'field': key,
                            'old': str(raw_data[key])[:30],
                            'new': str(mapped_data[key])[:30]
                        })
                else:
                    comparison['fields_lost'].append(key)

            # فیلدهای اضافه شده
            for key in mapped_data.keys():
                if key not in raw_data:
                    comparison['fields_added'].append(key)

            # محاسبه تکمیل داده
            important_fields = ['title', 'price', 'brand', 'model', 'year']
            present_important = sum(1 for field in important_fields if mapped_data.get(field))
            comparison['data_completeness'] = (present_important / len(important_fields)) * 100

            self.debugger.log("نتیجه مقایسه", "INFO", comparison)

        except Exception as e:
            self.debugger.log(f"خطا در مقایسه: {str(e)}", "ERROR")

    def _simulate_database_save(self, raw_data: dict, mapped_data: dict, platform_name: str, car_num: int):
        """شبیه‌سازی ذخیره در دیتابیس"""
        self.debugger.log(f"💾 شبیه‌سازی ذخیره دیتابیس - ماشین {car_num}", "INFO")

        try:
            # شبیه‌سازی ساخت hash
            data_string = json.dumps(raw_data, sort_keys=True, ensure_ascii=False)
            data_hash = hashlib.sha256(data_string.encode('utf-8')).hexdigest()[:16]

            # داده‌هایی که در RawCarData ذخیره می‌شوند
            raw_car_data_fields = {
                'platform_name': platform_name,
                'data_hash': data_hash,
                'raw_data': raw_data,
                'extracted_fields': mapped_data,  # این همان چیزیه که گم می‌شه!
                'scraped_at': timezone.now().isoformat(),
                'processing_attempts': 0
            }

            # بررسی کیفیت داده‌ها
            quality_check = {
                'has_basic_info': bool(mapped_data.get('title') or mapped_data.get('brand')),
                'has_price': bool(mapped_data.get('price')),
                'hash_length': len(data_hash),
                'extracted_fields_count': len(mapped_data),
                'raw_data_size': len(json.dumps(raw_data))
            }

            self.debugger.log("آماده‌سازی برای دیتابیس", "SUCCESS", raw_car_data_fields)
            self.debugger.log("بررسی کیفیت", "INFO", quality_check)

            # تحلیل مشکلات احتمالی
            issues = []
            if not mapped_data.get('title') and not mapped_data.get('brand'):
                issues.append("فیلدهای اصلی (title/brand) موجود نیست")
            if not mapped_data.get('price'):
                issues.append("قیمت موجود نیست")
            if len(mapped_data) < 3:
                issues.append("تعداد فیلدهای استخراج شده کم است")

            if issues:
                self.debugger.log("مشکلات احتمالی", "WARNING", issues)
            else:
                self.debugger.log("داده آماده ذخیره است", "SUCCESS")

        except Exception as e:
            self.debugger.log(f"خطا در شبیه‌سازی ذخیره: {str(e)}", "ERROR")

    def _compare_with_existing_data(self, platform_name: str):
        """مقایسه با داده‌های موجود"""
        self.debugger.log("🔍 مقایسه با داده‌های موجود در دیتابیس", "INFO")

        try:
            platform = Platform.objects.filter(name__icontains=platform_name).first()
            if not platform:
                self.debugger.log("پلتفرم در دیتابیس یافت نشد", "WARNING")
                return

            recent_records = RawCarData.objects.filter(platform=platform)[:5]

            if not recent_records:
                self.debugger.log("هیچ داده‌ای در دیتابیس یافت نشد", "WARNING")
                return

            db_analysis = {
                'total_records': RawCarData.objects.filter(platform=platform).count(),
                'recent_records_analyzed': len(recent_records),
                'field_analysis': {}
            }

            # تحلیل فیلدهای موجود در دیتابیس
            for record in recent_records:
                raw_fields = list(record.raw_data.keys()) if record.raw_data else []
                extracted_fields = list(record.extracted_fields.keys()) if record.extracted_fields else []

                analysis_key = f"record_{record.id}"
                db_analysis['field_analysis'][analysis_key] = {
                    'raw_fields_count': len(raw_fields),
                    'extracted_fields_count': len(extracted_fields),
                    'raw_fields': raw_fields[:10],  # نمایش 10 تای اول
                    'extracted_fields': extracted_fields
                }

            self.debugger.log("تحلیل داده‌های موجود", "SUCCESS", db_analysis)

        except Exception as e:
            self.debugger.log(f"خطا در مقایسه با دیتابیس: {str(e)}", "ERROR")

    def _final_analysis(self):
        """خلاصه و نتیجه‌گیری نهایی"""
        self.debugger.log("📋 خلاصه و نتیجه‌گیری", "INFO")

        try:
            # آنالیز کل لاگ
            total_steps = len(self.debugger.debug_log)
            error_count = len([log for log in self.debugger.debug_log if log['level'] == 'ERROR'])
            warning_count = len([log for log in self.debugger.debug_log if log['level'] == 'WARNING'])
            success_count = len([log for log in self.debugger.debug_log if log['level'] == 'SUCCESS'])

            summary = {
                'total_analysis_steps': total_steps,
                'errors_found': error_count,
                'warnings_issued': warning_count,
                'successful_steps': success_count,
                'success_rate_percent': round((success_count / total_steps) * 100, 1) if total_steps > 0 else 0
            }

            # استخراج مشکلات اصلی
            main_issues = []
            for log_entry in self.debugger.debug_log:
                if log_entry['level'] == 'ERROR':
                    main_issues.append(log_entry['message'])

            if main_issues:
                summary['main_issues'] = main_issues[:5]  # 5 تای اول

            self.debugger.log("خلاصه نهایی", "INFO", summary)

            # پیشنهادات
            recommendations = []
            if error_count > 0:
                recommendations.append("بررسی خطاهای گزارش شده و رفع آنها")
            if warning_count > warning_count // 2:  # بیش از نیمی warning
                recommendations.append("بررسی هشدارها برای بهینه‌سازی")

            recommendations.extend([
                "بررسی کامل بودن field mapping ها",
                "اطمینان از عبور صحیح داده‌ها از raw_data به extracted_fields",
                "بهینه‌سازی mapperها برای حفظ حداکثر داده‌ها"
            ])

            if recommendations:
                self.debugger.log("پیشنهادات", "INFO", recommendations)

        except Exception as e:
            self.debugger.log(f"خطا در نتیجه‌گیری: {str(e)}", "ERROR")

    def _save_debug_log(self, platform_name: str):
        """ذخیره لاگ کامل در فایل"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"debug_log_{platform_name}_{timestamp}.json"

            log_data = {
                'platform': platform_name,
                'timestamp': timestamp,
                'total_steps': len(self.debugger.debug_log),
                'debug_log': self.debugger.debug_log
            }

            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(log_data, f, ensure_ascii=False, indent=2, default=str)

            self.debugger.log(f"لاگ در فایل {filename} ذخیره شد", "SUCCESS")

        except Exception as e:
            self.debugger.log(f"خطا در ذخیره لاگ: {str(e)}", "ERROR")


# =================== اسکریپت های کمکی اضافی ===================

class FieldComparisonAnalyzer:
    """تحلیل دقیق‌تر مقایسه فیلدها"""

    def __init__(self, debugger):
        self.debugger = debugger

    def deep_field_analysis(self, raw_data: dict, mapped_data: dict, platform_name: str):
        """تحلیل عمیق فیلدها"""
        self.debugger.log("🔬 تحلیل عمیق فیلدها", "INFO")

        analysis = {
            'critical_fields_missing': [],
            'value_transformation_issues': [],
            'data_type_changes': [],
            'field_mapping_gaps': []
        }

        # فیلدهای بحرانی که باید موجود باشند
        critical_fields = {
            'opensooq': ['title', 'brand', 'model', 'price', 'year', 'mileage', 'currency'],
            'sooqcars': ['title', 'brand', 'model', 'price', 'year', 'currency', 'phone_number'],
            'dubizzle': ['title', 'brand', 'model', 'price', 'year', 'mileage', 'location']
        }

        expected_fields = critical_fields.get(platform_name, critical_fields['opensooq'])

        for field in expected_fields:
            if field in raw_data and field not in mapped_data:
                analysis['critical_fields_missing'].append({
                    'field': field,
                    'raw_value': str(raw_data[field])[:50],
                    'reason': 'موجود در raw اما در mapped نیست'
                })
            elif field in raw_data and field in mapped_data:
                raw_val = raw_data[field]
                mapped_val = mapped_data[field]

                # بررسی تغییر نوع داده
                if type(raw_val) != type(mapped_val):
                    analysis['data_type_changes'].append({
                        'field': field,
                        'raw_type': type(raw_val).__name__,
                        'mapped_type': type(mapped_val).__name__,
                        'raw_value': str(raw_val)[:30],
                        'mapped_value': str(mapped_val)[:30]
                    })

                # بررسی تغییرات مقدار مشکوک
                if str(raw_val) != str(mapped_val):
                    if len(str(raw_val)) > len(str(mapped_val)) + 10:  # کاهش چشمگیر محتوا
                        analysis['value_transformation_issues'].append({
                            'field': field,
                            'issue': 'کاهش چشمگیر محتوا',
                            'raw_length': len(str(raw_val)),
                            'mapped_length': len(str(mapped_val))
                        })

        self.debugger.log("نتایج تحلیل عمیق", "INFO", analysis)
        return analysis


class ScraperFlowValidator:
    """اعتبارسنجی کامل فلو اسکرپر"""

    def __init__(self, debugger):
        self.debugger = debugger

    def validate_scraper_flow(self, platform_name: str, scraper, raw_data_list: list):
        """اعتبارسنجی کامل فلو"""
        self.debugger.log("✅ اعتبارسنجی فلو اسکرپر", "INFO")

        validation_results = {
            'scraper_initialization': self._validate_scraper_setup(scraper),
            'data_extraction': self._validate_data_extraction(raw_data_list),
            'data_consistency': self._validate_data_consistency(raw_data_list, platform_name),
            'mapper_functionality': self._validate_mapper_functionality(platform_name, raw_data_list)
        }

        # نمره کلی
        total_score = 0
        max_score = 0
        for section, results in validation_results.items():
            if isinstance(results, dict) and 'score' in results:
                total_score += results['score']
                max_score += results.get('max_score', 10)

        overall_score = (total_score / max_score * 100) if max_score > 0 else 0
        validation_results['overall_score'] = round(overall_score, 1)

        self.debugger.log("نتایج اعتبارسنجی", "SUCCESS", validation_results)
        return validation_results

    def _validate_scraper_setup(self, scraper):
        """اعتبارسنجی راه‌اندازی اسکرپر"""
        results = {'score': 0, 'max_score': 10, 'issues': []}

        # بررسی‌های پایه
        if hasattr(scraper, 'driver') or hasattr(scraper, 'session'):
            results['score'] += 3
        else:
            results['issues'].append('اسکرپر به درستی راه‌اندازی نشده')

        if hasattr(scraper, 'config'):
            results['score'] += 2
        else:
            results['issues'].append('تنظیمات اسکرپر موجود نیست')

        if hasattr(scraper, 'extract_listing_urls') and hasattr(scraper, 'extract_car_data'):
            results['score'] += 5
        else:
            results['issues'].append('متدهای اصلی اسکرپر موجود نیست')

        return results

    def _validate_data_extraction(self, raw_data_list):
        """اعتبارسنجی استخراج داده"""
        results = {'score': 0, 'max_score': 10, 'issues': []}

        if not raw_data_list:
            results['issues'].append('هیچ داده‌ای استخراج نشده')
            return results

        results['score'] += 3  # داده استخراج شده

        # بررسی کیفیت داده‌ها
        valid_records = 0
        for data in raw_data_list:
            if isinstance(data, dict) and len(data) > 3:
                valid_records += 1

        if valid_records == len(raw_data_list):
            results['score'] += 4
        elif valid_records > len(raw_data_list) // 2:
            results['score'] += 2
            results['issues'].append('برخی رکوردها کیفیت پایین دارند')
        else:
            results['issues'].append('اکثر رکوردها کیفیت پایین دارند')

        # بررسی تنوع فیلدها
        all_fields = set()
        for data in raw_data_list:
            all_fields.update(data.keys())

        if len(all_fields) > 8:
            results['score'] += 3
        elif len(all_fields) > 5:
            results['score'] += 2
        else:
            results['issues'].append('تنوع فیلدهای استخراج شده کم است')

        return results

    def _validate_data_consistency(self, raw_data_list, platform_name):
        """اعتبارسنجی یکنواختی داده‌ها"""
        results = {'score': 0, 'max_score': 10, 'issues': []}

        if len(raw_data_list) < 2:
            results['score'] = 5  # نمی‌تونیم یکنواختی رو بررسی کنیم
            return results

        # بررسی یکنواختی فیلدها
        first_record_fields = set(raw_data_list[0].keys())
        consistent_fields = 0

        for data in raw_data_list[1:]:
            current_fields = set(data.keys())
            common_fields = first_record_fields.intersection(current_fields)
            if len(common_fields) > len(first_record_fields) * 0.7:
                consistent_fields += 1

        if consistent_fields == len(raw_data_list) - 1:
            results['score'] += 5
        elif consistent_fields > (len(raw_data_list) - 1) // 2:
            results['score'] += 3
            results['issues'].append('یکنواختی فیلدها متوسط است')
        else:
            results['issues'].append('فیلدها در رکوردهای مختلف یکنواخت نیستند')

        # بررسی یکنواختی نوع داده‌ها
        field_types_consistency = {}
        for data in raw_data_list:
            for field, value in data.items():
                if field not in field_types_consistency:
                    field_types_consistency[field] = []
                field_types_consistency[field].append(type(value).__name__)

        inconsistent_types = 0
        for field, types in field_types_consistency.items():
            if len(set(types)) > 1:
                inconsistent_types += 1

        if inconsistent_types == 0:
            results['score'] += 5
        elif inconsistent_types < len(field_types_consistency) // 4:
            results['score'] += 3
        else:
            results['issues'].append('نوع داده‌ها در فیلدهای مختلف یکنواخت نیست')

        return results

    def _validate_mapper_functionality(self, platform_name, raw_data_list):
        """اعتبارسنجی عملکرد mapper"""
        results = {'score': 0, 'max_score': 10, 'issues': []}

        try:
            mapper_classes = {
                'opensooq': OpenSooqFieldMapper,
                'sooqcars': SooqCarsFieldMapper,
                'dubizzle': DubizzleFieldMapper
            }

            mapper = mapper_classes[platform_name]()
            results['score'] += 2  # mapper ساخته شد

            # تست mapping روی نمونه داده
            successful_mappings = 0
            total_mappings = min(len(raw_data_list), 3)  # حداکثر 3 تا تست

            for i, raw_data in enumerate(raw_data_list[:total_mappings]):
                try:
                    mapped = mapper.map_fields(raw_data)
                    if isinstance(mapped, dict) and len(mapped) > 0:
                        successful_mappings += 1
                        # بررسی وجود فیلدهای اساسی
                        essential_fields = ['title', 'brand', 'price']
                        present_essential = sum(1 for f in essential_fields if mapped.get(f))
                        if present_essential >= 2:
                            results['score'] += 2
                except Exception as e:
                    results['issues'].append(f'خطا در mapping رکورد {i + 1}: {str(e)[:50]}')

            if successful_mappings == total_mappings:
                results['score'] += 4
            elif successful_mappings > 0:
                results['score'] += 2
                results['issues'].append('برخی mapping ها ناموفق بودند')
            else:
                results['issues'].append('تمام mapping ها ناموفق بودند')

        except Exception as e:
            results['issues'].append(f'خطا در ساخت mapper: {str(e)[:50]}')

        return results

    # اضافه کردن به کلاس Command
    def _run_advanced_analysis(self, platform_name: str, raw_data_list: list, scraper):
        """تحلیل پیشرفته اضافی"""
        self.debugger.log("🚀 تحلیل پیشرفته", "INFO")

        try:
            # تحلیل مقایسه فیلدها
            if raw_data_list:
                analyzer = FieldComparisonAnalyzer(self.debugger)
                mapper_classes = {
                    'opensooq': OpenSooqFieldMapper,
                    'sooqcars': SooqCarsFieldMapper,
                    'dubizzle': DubizzleFieldMapper
                }

                mapper = mapper_classes[platform_name]()

                for i, raw_data in enumerate(raw_data_list[:2]):  # فقط 2 تای اول
                    try:
                        mapped_data = mapper.map_fields(raw_data)
                        deep_analysis = analyzer.deep_field_analysis(raw_data, mapped_data, platform_name)

                        if deep_analysis['critical_fields_missing']:
                            self.debugger.log(f"⚠️  فیلدهای مهم گمشده در ماشین {i + 1}", "WARNING",
                                              deep_analysis['critical_fields_missing'])

                    except Exception as e:
                        self.debugger.log(f"خطا در تحلیل عمیق ماشین {i + 1}: {str(e)}", "ERROR")

            # اعتبارسنجی کامل فلو
            validator = ScraperFlowValidator(self.debugger)
            validation_results = validator.validate_scraper_flow(platform_name, scraper, raw_data_list)

            self.debugger.log("🏆 نمره کلی سیستم", "SUCCESS", {
                'overall_score': validation_results.get('overall_score', 0),
                'grade': self._get_grade(validation_results.get('overall_score', 0))
            })

        except Exception as e:
            self.debugger.log(f"خطا در تحلیل پیشرفته: {str(e)}", "ERROR")
            self.debugger.log("Stack trace", "ERROR", traceback.format_exc())

    def _get_grade(self, score):
        """تبدیل امتیاز به درجه"""
        if score >= 90:
            return "عالی (A+)"
        elif score >= 80:
            return "خوب (A)"
        elif score >= 70:
            return "متوسط رو به بالا (B+)"
        elif score >= 60:
            return "متوسط (B)"
        elif score >= 50:
            return "ضعیف (C)"
        else:
            return "بسیار ضعیف (F)"

    # اضافه کردن _run_advanced_analysis به handle method
    def handle(self, *args, **options):
        platform_name = options['platform']
        cars_to_test = options['cars']
        save_log = options['save_log']
        compare_existing = options['compare_existing']

        self.debugger = DataFlowDebugger(self.stdout)

        self.stdout.write(f"\n{'=' * 80}")
        self.stdout.write(f"🔍 تحلیل کامل مسیر داده‌ها - {platform_name.upper()}")
        self.stdout.write(f"{'=' * 80}\n")

        scraper = None
        raw_cars_data = []

        try:
            # مرحله 1: بررسی platform و mapper ها
            self._analyze_platform_setup(platform_name)

            # مرحله 2: ساخت و تست اسکرپر
            scraper = self._create_and_test_scraper(platform_name)

            # مرحله 3: استخراج داده خام
            raw_cars_data = self._extract_raw_data(scraper, cars_to_test)

            # مرحله 4: تحلیل mapper ها
            mapper = self._analyze_mapper(platform_name)

            # مرحله 5: تست mapping برای هر ماشین
            for i, raw_data in enumerate(raw_cars_data):
                self.debugger.log(f"🚗 تحلیل ماشین {i + 1}/{len(raw_cars_data)}", "INFO")
                self._analyze_single_car_flow(raw_data, mapper, platform_name, i + 1)

            # مرحله 6: تحلیل پیشرفته
            self._run_advanced_analysis(platform_name, raw_cars_data, scraper)

            # مرحله 7: مقایسه با داده‌های موجود (اگر خواسته شده)
            if compare_existing:
                self._compare_with_existing_data(platform_name)

            # مرحله 8: خلاصه و نتیجه‌گیری
            self._final_analysis()

            # ذخیره لاگ (اگر خواسته شده)
            if save_log:
                self._save_debug_log(platform_name)

        except Exception as e:
            self.debugger.log(f"خطای کلی در تحلیل: {str(e)}", "ERROR", traceback.format_exc())
        finally:
            if scraper:
                try:
                    scraper.cleanup()
                except:
                    pass

#