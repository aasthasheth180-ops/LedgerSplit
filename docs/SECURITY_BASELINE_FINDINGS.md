# Published Debian image findings

Source: the Trivy table in the [Kubernetes job for baseline CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435/job/144027110060). The summary reports **83 OS findings (82 high, one critical)**. The available table contains **81 package/CVE rows across 28 binary packages and 36 distinct advisories**. The two unaccounted entries cannot be identified from this log. The scanner reported no fixed version for the installed release in any visible row. Debian tracker statuses and versions below were checked on December 3, 2026. The first fixed source version in unstable can differ from the current version published in a suite.

| Binary package | Debian source | Installed version | Advisory | Severity | Trivy status | Trixie status | First fixed in unstable | Currently fixed suites |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) | CRITICAL | affected | Vulnerable | `2.14.5+dfsg-0.1` | forky, sid `2.15.4+dfsg-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libacl1 | acl | `2.3.2-2+b1` | [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | HIGH | affected | Vulnerable | `2.4.0-1` | forky, sid `2.4.0-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libcurl4t64 | curl | `8.14.1-2+deb13u7` | [CVE-2026-12064](https://security-tracker.debian.org/tracker/CVE-2026-12064) | HIGH | affected | Vulnerable | `8.21.0~rc3-1` | forky `8.24.0~rc2-1`<br>sid `8.24.0~rc3-1` |
| libcurl4t64 | curl | `8.14.1-2+deb13u7` | [CVE-2026-8458](https://security-tracker.debian.org/tracker/CVE-2026-8458) | HIGH | affected | Vulnerable | `8.21.0~rc2-1` | forky `8.24.0~rc2-1`<br>sid `8.24.0~rc3-1` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-113351](https://security-tracker.debian.org/tracker/CVE-2026-113351) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-115506](https://security-tracker.debian.org/tracker/CVE-2026-115506) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-117610](https://security-tracker.debian.org/tracker/CVE-2026-117610) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-118370](https://security-tracker.debian.org/tracker/CVE-2026-118370) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-137992](https://security-tracker.debian.org/tracker/CVE-2026-137992) | HIGH | affected | Vulnerable | `(unfixed)` | No fixed version listed |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libncursesw6 | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libssl3t64 | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| libssl3t64 | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| libsystemd0 | systemd | `257.13-1~deb13u1` | [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | HIGH | affected | Vulnerable | `261.2-1` | forky `262.2-1`<br>sid `263~rc1-2` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-73066](https://security-tracker.debian.org/tracker/CVE-2026-73066) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88047](https://security-tracker.debian.org/tracker/CVE-2026-88047) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88048](https://security-tracker.debian.org/tracker/CVE-2026-88048) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88051](https://security-tracker.debian.org/tracker/CVE-2026-88051) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88052](https://security-tracker.debian.org/tracker/CVE-2026-88052) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88053](https://security-tracker.debian.org/tracker/CVE-2026-88053) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtiff6 | tiff | `4.7.0-3+deb13u3` | [CVE-2026-52490](https://security-tracker.debian.org/tracker/CVE-2026-52490) | HIGH | affected | Vulnerable | `4.7.2-1` | forky, sid `4.7.2-1` |
| libtinfo6 | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| libudev1 | systemd | `257.13-1~deb13u1` | [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | HIGH | affected | Vulnerable | `261.2-1` | forky `262.2-1`<br>sid `263~rc1-2` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libx11-6 | libx11 | `2:1.8.12-1` | [CVE-2026-88806](https://security-tracker.debian.org/tracker/CVE-2026-88806) | HIGH | affected | Vulnerable | `2:1.8.14-1` | forky, sid `2:1.8.14-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-74860](https://security-tracker.debian.org/tracker/CVE-2026-74860) | HIGH | affected | Vulnerable | `2.15.3+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86138](https://security-tracker.debian.org/tracker/CVE-2026-86138) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86140](https://security-tracker.debian.org/tracker/CVE-2026-86140) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86142](https://security-tracker.debian.org/tracker/CVE-2026-86142) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86143](https://security-tracker.debian.org/tracker/CVE-2026-86143) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86144](https://security-tracker.debian.org/tracker/CVE-2026-86144) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxrender1 | libxrender | `1:0.9.12-1` | [CVE-2026-88807](https://security-tracker.debian.org/tracker/CVE-2026-88807) | HIGH | affected | Vulnerable | `1:0.9.13-1` | forky, sid `1:0.9.13-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| ncurses-base | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| openssl | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl-provider-legacy | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl-provider-legacy | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| perl-base | perl | `5.40.1-6+deb13u1` | [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | HIGH | fix_deferred | Vulnerable | `5.42.3-1` | forky, sid `5.44.0-3` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-73066](https://security-tracker.debian.org/tracker/CVE-2026-73066) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88047](https://security-tracker.debian.org/tracker/CVE-2026-88047) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88048](https://security-tracker.debian.org/tracker/CVE-2026-88048) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88051](https://security-tracker.debian.org/tracker/CVE-2026-88051) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88052](https://security-tracker.debian.org/tracker/CVE-2026-88052) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88053](https://security-tracker.debian.org/tracker/CVE-2026-88053) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
