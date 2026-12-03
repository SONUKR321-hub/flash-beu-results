
import requests
import time
import logging
import re
from typing import List, Dict, Optional, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "https://beu-bih.ac.in/backend/v1/result/get-result"
TOKEN_URL = "https://beu-bih.ac.in/backend/v1/result/token"

class BEUApiClient:
    def __init__(self):
        self.session = requests.Session()
        # Keep normal TLS certificate verification enabled and identify this client
        # honestly. A single session also keeps BEU's one-use token flow consistent.
        self.session.headers.update({
            "User-Agent": "BEUFlash/2.0 (https://github.com/SONUKR321-hub/flash-beu-results)",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://beu-bih.ac.in/result-one",
        })
        self.request_delay_seconds = 0.75
        self.last_error = None

    @staticmethod
    def _verification_state(response) -> Optional[str]:
        """Return a stop reason for a challenge or access/rate-limit response."""
        if response.status_code == 429:
            return "rate_limited"
        body = (response.text or "").casefold()
        challenge_markers = (
            "captcha", "cloudflare", "cf-challenge", "challenge-platform",
            "verify you are human", "human verification",
        )
        if any(marker in body for marker in challenge_markers):
            return "verification_required"
        if response.status_code == 403:
            return "access_denied"
        return None

    def fetch_result(self, registration_no: str, semester: str, batch_year: int, exam_held: str) -> Optional[Dict[str, Any]]:
        """Fetch one result. Stop immediately if BEU requests verification or rate-limits."""
        self.last_error = None

        if exam_held == "ASPX_2023_SEM1":
            return self._fetch_aspx_2023_sem1(registration_no)
        if exam_held == "ASPX_2023_SEM2":
            return self._fetch_aspx_2023_sem2(registration_no)

        try:
            b_yr = int(batch_year)
            if b_yr == 23 and semester == "I":
                return self._fetch_aspx_2023_sem1(registration_no)
            if b_yr == 23 and semester == "II":
                return self._fetch_aspx_2023_sem2(registration_no)
        except (TypeError, ValueError):
            self.last_error = "invalid_lookup"
            return None

        try:
            token_response = self.session.get(TOKEN_URL, timeout=10)
            block_state = self._verification_state(token_response)
            if block_state:
                self.last_error = block_state
                return None
            if token_response.status_code != 200:
                self.last_error = "api_unavailable"
                logger.warning("BEU token endpoint returned HTTP %s.", token_response.status_code)
                return None
            token = token_response.json().get("token")
        except (requests.RequestException, ValueError) as e:
            self.last_error = "api_unavailable"
            logger.warning("BEU token request failed: %s", e)
            return None

        if not token:
            self.last_error = "api_unavailable"
            logger.warning("BEU did not return an API token.")
            return None

        params = {
            "year": batch_year,
            "redg_no": registration_no,
            "semester": semester,
            "exam_held": exam_held,
            "token": token,
        }
        try:
            response = self.session.get(BASE_URL, params=params, timeout=10)
            block_state = self._verification_state(response)
            if block_state:
                self.last_error = block_state
                return None

            if response.status_code == 200:
                try:
                    data = response.json()
                    api_status = data.get("status")
                    if api_status in (429, "429"):
                        self.last_error = "rate_limited"
                    elif api_status in (401, 403, "401", "403"):
                        self.last_error = "access_denied"
                    if api_status == 200 and data.get("data"):
                        return data["data"]
                except ValueError:
                    self.last_error = "api_unavailable"
                    logger.warning("BEU returned a non-JSON result response.")
            elif response.status_code >= 500:
                self.last_error = "api_unavailable"
                logger.warning("BEU result endpoint returned HTTP %s.", response.status_code)
            return None
        except requests.RequestException as e:
            self.last_error = "api_unavailable"
            logger.warning("BEU result request failed: %s", e)
            return None

    def fetch_batch_results(
        self,
        start_reg: int,
        end_reg: int,
        branch_code: str,
        college_code: Any,
        batch_year: int,
        semester: str,
        exam_held: str,
        include_lateral: bool = False,
        workers: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Fetch a bounded range sequentially using the official BEU API.

        The workers argument remains for compatibility, but is intentionally not
        used: concurrent requests can race BEU's one-use token and trigger
        rate limits or verification challenges.
        """
        if isinstance(college_code, str):
            colleges = [college_code]
        else:
            colleges = list(college_code)

        results: List[Dict[str, Any]] = []
        self.last_error = None
        if end_reg < start_reg or not colleges:
            self.last_error = "invalid_range"
            return results

        record_count = (end_reg - start_reg + 1 + (30 if include_lateral else 0)) * len(colleges)
        if record_count > 200:
            self.last_error = "range_too_large"
            return results

        def generate_reg_nos():
            for c_code in colleges:
                for roll in range(start_reg, end_reg + 1):
                    yield f"{batch_year}{branch_code}{c_code}{roll:03d}", batch_year
                if include_lateral:
                    le_batch = batch_year + 1
                    for roll in range(901, 931):
                        yield f"{le_batch}{branch_code}{c_code}{roll:03d}", le_batch

        reg_nos = list(generate_reg_nos())
        for index, (reg_no, year_param) in enumerate(reg_nos):
            result = self.fetch_result(reg_no, semester, year_param, exam_held)
            if result:
                results.append(result)
            if self.last_error:
                break
            if index < len(reg_nos) - 1:
                time.sleep(self.request_delay_seconds)

        return results


    def _fetch_aspx_2023_sem1(self, registration_no: str) -> Optional[Dict[str, Any]]:
        return self._fetch_aspx_legacy(
            registration_no,
            url="https://results.beup.ac.in/BTech1stSem2023_B2023Results.aspx",
            semester="I",
            exam_held="July/2024",
        )


    def _fetch_aspx_2023_sem2(self, registration_no: str) -> Optional[Dict[str, Any]]:
        return self._fetch_aspx_legacy(
            registration_no,
            url="https://results.beup.ac.in/BTech2ndSem2024_B2023Results.aspx",
            semester="II",
            exam_held="Jan/2025",
        )

    def _fetch_aspx_legacy(self, registration_no: str, url: str, semester: str, exam_held: str) -> Optional[Dict[str, Any]]:
        """Generic ASPX scraper for BEU legacy result portals."""
        try:
            res = self.session.get(url, timeout=10)
            block_state = self._verification_state(res)
            if block_state:
                self.last_error = block_state
                return None
            viewstate_match = re.search(r'id="__VIEWSTATE"\s+value="([^"]+)"', res.text)
            eventval_match = re.search(r'id="__EVENTVALIDATION"\s+value="([^"]+)"', res.text)
            if not viewstate_match or not eventval_match:
                return None
            data = {
                "__VIEWSTATE": viewstate_match.group(1),
                "__EVENTVALIDATION": eventval_match.group(1),
                "ctl00$ContentPlaceHolder1$TextBox_RegNo": registration_no,
                "ctl00$ContentPlaceHolder1$Button_Show": "Show Result"
            }
            res_post = self.session.post(url, data=data, timeout=10)
            block_state = self._verification_state(res_post)
            if block_state:
                self.last_error = block_state
                return None
            html = res_post.text
            if "You may have entered a Wrong Registration Number" in html and "StudentNameLabel" not in html:
                return None
            def _get(pattern):
                m = re.search(pattern, html)
                return m.group(1).strip() if m else None
            name = _get(r'id="ContentPlaceHolder1_DataList1_StudentNameLabel_0"[^>]*>([^<]+)</span>')
            if not name:
                return None
            sgpa_str = _get(r'id="ContentPlaceHolder1_DataList5_GROSSTHEORYTOTALLabel_0"[^>]*>([^<]+)</span>')
            father = _get(r'id="ContentPlaceHolder1_DataList1_FatherNameLabel_0"[^>]*>([^<]+)</span>')
            mother = _get(r'id="ContentPlaceHolder1_DataList1_MotherNameLabel_0"[^>]*>([^<]+)</span>')
            college_code = _get(r'id="ContentPlaceHolder1_DataList1_CollegeCodeLabel_0"[^>]*>([^<]+)</span>')
            college_name = _get(r'id="ContentPlaceHolder1_DataList1_CollegeNameLabel_0"[^>]*>([^<]+)</span>')
            course_name = _get(r'id="ContentPlaceHolder1_DataList1_CourseLabel_0"[^>]*>([^<]+)</span>')
            remark = _get(r'id="ContentPlaceHolder1_DataList3_remarkLabel_0"[^>]*>([^<]*)</span>')
            status = "PASS" if not remark else "FAIL"
            
            # Helper to extract subjects from a specific HTML block
            def _extract_subjects(html_block):
                rows = re.findall(
                    r'<td align="center">([^<]+)</td><td align="left">([^<]+)</td>'
                    r'<td align="center">([^<]+)</td><td align="center">([^<]+)</td>'
                    r'<td align="center">([^<]+)</td><td align="center">([^<]+)</td>'
                    r'<td align="center">([^<]+)</td>',
                    html_block
                )
                subjects = []
                for row in rows:
                    code, subj_name, ese, ia, total, grade, credit = row
                    try: credit_f = float(credit)
                    except ValueError: credit_f = None
                    subjects.append({
                        "code": code.strip(), "name": subj_name.strip(),
                        "ese": ese.strip(), "ia": ia.strip(),
                        "total": total.strip(), "grade": grade.strip(), "credit": credit_f,
                    })
                return subjects

            # Isolate GridView1 (Theory) and GridView2 (Practical) blocks
            theory_block = ""
            prac_block = ""
            gv1_match = re.search(r'id="ContentPlaceHolder1_GridView1"[^>]*>(.*?)</table>', html, re.DOTALL)
            if gv1_match: theory_block = gv1_match.group(1)
            
            gv2_match = re.search(r'id="ContentPlaceHolder1_GridView2"[^>]*>(.*?)</table>', html, re.DOTALL)
            if gv2_match: prac_block = gv2_match.group(1)

            theory_subjects = _extract_subjects(theory_block)
            practical_subjects = _extract_subjects(prac_block)

            return {
                "redg_no": registration_no,
                "name": name.strip(),
                "father_name": father.strip() if father else None,
                "mother_name": mother.strip() if mother else None,
                "college_code": college_code.strip() if college_code else None,
                "college_name": college_name.strip().title() if college_name else None,
                "course": course_name.strip().title() if course_name else None,
                "semester": semester,
                "exam_held": exam_held,
                "sgpa": [sgpa_str] if sgpa_str else [],
                "cgpa": sgpa_str,
                "fail_any": status,
                "theorySubjects": theory_subjects,
                "practicalSubjects": practical_subjects,
                "raw_html": html,
            }
        except requests.RequestException as e:
            self.last_error = "api_unavailable"
            logger.warning("ASPX legacy request failed for %s: %s", registration_no, e)
        return None
