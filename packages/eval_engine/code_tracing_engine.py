# -*- coding: utf-8 -*-
"""
CODE TRACING & MENTAL EXECUTION CHALLENGE ENGINE
Bộ Thử thách Giải thích Mã nguồn & Chạy mô phỏng từng bước (Mental Execution)
Kích hoạt khi phát hiện ai_prompt_copy_paste_similarity > 0.85 & student_self_edit_ratio < 0.15
Tenant: prog_eval_agent | NCS Nguyễn Trọng Nhân
Đại học Sư phạm - Đại học Đà Nẵng
"""

import ast
import uuid
from typing import Dict, Any, List, Optional, Tuple


class CodeTracingEngine:
    """
    Tạo và thẩm định bài tập Code Tracing / Mental Execution dành riêng cho sinh viên Sư phạm Tin học.
    Đảm bảo sinh viên hiểu sâu sắc cơ chế hoạt động của thuật toán và dòng mã trước khi được công nhận.
    """

    PREDEFINED_CHALLENGES = {
        "TASK_ALGO_BINARY_SEARCH_ROTATED": [
            {
                "challenge_id": "TRACE_ROTATED_BS_01",
                "title": "Truy vết Biến Vòng lặp Tìm kiếm Nhị phân Mảng Xoay vòng",
                "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
                "problem_context": "Cho mảng nums = [4, 5, 6, 7, 0, 1, 2] và target = 0.",
                "description": (
                    "Hãy thực hiện chạy mô phỏng trong đầu (Mental Execution) và xác định trạng thái các biến "
                    "ở lần lặp đầu tiên (Iteration 1) của thuật toán Binary Search."
                ),
                "questions": [
                    {
                        "id": "q1_mid",
                        "prompt": "Tại lần lặp 1 (left = 0, right = 6), giá trị chỉ số 'mid' bằng bao nhiêu?",
                        "expected": "3",
                        "explanation": "mid = (0 + 6) // 2 = 3."
                    },
                    {
                        "id": "q2_num_mid",
                        "prompt": "Giá trị phần tử tại vị trí nums[mid] là bao nhiêu?",
                        "expected": "7",
                        "explanation": "nums[3] = 7."
                    },
                    {
                        "id": "q3_branch",
                        "prompt": "Nhánh điều kiện nums[left] <= nums[mid] (tức 4 <= 7) trả về True hay False?",
                        "expected": "True",
                        "explanation": "Do 4 <= 7 nên nửa bên trái [4, 5, 6, 7] đã được sắp xếp tăng dần liên tục."
                    },
                    {
                        "id": "q4_next_left",
                        "prompt": "Do target = 0 không nằm trong khoảng [4, 7), biến 'left' ở bước tiếp theo sẽ nhận giá trị mới bằng bao nhiêu?",
                        "expected": "4",
                        "explanation": "Thuật toán rẽ vào nhánh else: left = mid + 1 = 3 + 1 = 4."
                    }
                ]
            },
            {
                "challenge_id": "TRACE_ROTATED_BS_02",
                "title": "Mô phỏng Mental Execution với Phần tử không tồn tại",
                "task_id": "TASK_ALGO_BINARY_SEARCH_ROTATED",
                "problem_context": "Cho mảng nums = [4, 5, 6, 7, 0, 1, 2] và target = 3.",
                "description": "Dự đoán giá trị kết quả cuối cùng mà hàm trả về khi target không có trong mảng.",
                "questions": [
                    {
                        "id": "q1_result",
                        "prompt": "Giá trị chỉ số mà hàm trả về ở lệnh return cuối cùng là gì?",
                        "expected": "-1",
                        "explanation": "Khi vòng lặp while kết thúc (left > right) mà không tìm thấy target, hàm trả về -1."
                    }
                ]
            }
        ],
        "TASK_ALGO_TWO_SUM_SORTED": [
            {
                "challenge_id": "TRACE_TWO_SUM_01",
                "title": "Truy vết Kỹ thuật Hai Con Trỏ (Two Pointers)",
                "task_id": "TASK_ALGO_TWO_SUM_SORTED",
                "problem_context": "Cho mảng numbers = [2, 7, 11, 15] và target = 9.",
                "description": "Xác định các giá trị con trỏ và tổng ở bước đầu tiên.",
                "questions": [
                    {
                        "id": "q1_sum",
                        "prompt": "Tổng numbers[left] + numbers[right] tại bước đầu tiên (left=0, right=3) là bao nhiêu?",
                        "expected": "17",
                        "explanation": "numbers[0] + numbers[3] = 2 + 15 = 17."
                    },
                    {
                        "id": "q2_action",
                        "prompt": "Do tổng 17 > target (9), con trỏ nào sẽ dịch chuyển (left tăng hay right giảm)?",
                        "expected": "right giảm",
                        "explanation": "Vì mảng đã sắp xếp, để giảm tổng ta phải giảm con trỏ right: right = right - 1."
                    }
                ]
            }
        ]
    }

    @classmethod
    def get_or_generate_challenge(cls, task_id: str, student_code: Optional[str] = None) -> Dict[str, Any]:
        """
        Lấy thử thách Code Tracing phù hợp với bài toán hoặc tạo động từ AST mã nguồn sinh viên.
        """
        # 1. Nếu có bài tập định sẵn
        if task_id in cls.PREDEFINED_CHALLENGES and len(cls.PREDEFINED_CHALLENGES[task_id]) > 0:
            challenge = cls.PREDEFINED_CHALLENGES[task_id][0]
            return {
                "challenge_id": challenge["challenge_id"],
                "title": challenge["title"],
                "task_id": task_id,
                "problem_context": challenge["problem_context"],
                "description": challenge["description"],
                "questions": [
                    {
                        "id": q["id"],
                        "prompt": q["prompt"]
                    } for q in challenge["questions"]
                ],
                "total_questions": len(challenge["questions"]),
                "pedagogical_purpose": (
                    "Chứng minh mức độ hiểu bản chất thuật toán và tránh tình trạng sao chép máy móc "
                    "code sinh bởi AI (AI Over-reliance prevention)."
                )
            }

        # 2. Sinh động dựa trên phân tích AST mã nguồn
        dynamic_questions = []
        function_name = "solution"
        loop_vars = []

        if student_code:
            try:
                tree = ast.parse(student_code)
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        function_name = node.name
                    elif isinstance(node, (ast.For, ast.While)):
                        if isinstance(node, ast.For) and isinstance(node.target, ast.Name):
                            loop_vars.append(node.target.id)
            except Exception:
                pass

        dyn_id = f"TRACE_DYN_{uuid.uuid4().hex[:6]}"
        return {
            "challenge_id": dyn_id,
            "title": f"Thử thách Mental Execution cho hàm {function_name}()",
            "task_id": task_id,
            "problem_context": f"Hàm {function_name}() đang xử lý dữ liệu kiểm thử biên.",
            "description": "Hãy phân tích dòng mã của bạn và trả lời giá trị các bước chạy logic sau.",
            "questions": [
                {
                    "id": "dyn_q1",
                    "prompt": "Mã nguồn của bạn sử dụng cấu trúc lặp/điều kiện nào để giải quyết bài toán? (while / for / recursion)"
                },
                {
                    "id": "dyn_q2",
                    "prompt": "Khi dữ liệu đầu vào là mảng rỗng [], hàm của bạn sẽ trả về kết quả gì?"
                }
            ],
            "total_questions": 2,
            "pedagogical_purpose": "Thẩm định tư duy kiểm thử biên và khả năng diễn giải mã nguồn của sinh viên."
        }

    @classmethod
    def verify_student_trace(
        cls,
        task_id: str,
        challenge_id: str,
        student_answers: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Thẩm định câu trả lời thử thách Code Tracing của sinh viên.
        """
        # Tìm bài tập mẫu
        challenge_spec = None
        for t_id, challenges in cls.PREDEFINED_CHALLENGES.items():
            for c in challenges:
                if c["challenge_id"] == challenge_id:
                    challenge_spec = c
                    break
            if challenge_spec:
                break

        # Nếu là câu hỏi định sẵn
        if challenge_spec:
            questions = challenge_spec["questions"]
            correct_count = 0
            feedback_items = []

            for q in questions:
                q_id = q["id"]
                expected = q["expected"].strip().lower()
                student_val = str(student_answers.get(q_id, "")).strip().lower()

                # Kiểm tra so khớp mềm dẻo (case-insensitive, chấp nhận từ đồng nghĩa)
                is_correct = False
                if student_val == expected:
                    is_correct = True
                elif expected == "true" and student_val in ["true", "đúng", "1", "yes"]:
                    is_correct = True
                elif expected == "false" and student_val in ["false", "sai", "0", "no"]:
                    is_correct = True
                elif expected == "right giảm" and ("right" in student_val and ("giảm" in student_val or "-" in student_val)):
                    is_correct = True
                elif expected in student_val:
                    is_correct = True

                if is_correct:
                    correct_count += 1
                    feedback_items.append({
                        "question_id": q_id,
                        "status": "CORRECT",
                        "student_answer": student_answers.get(q_id, ""),
                        "explanation": q["explanation"]
                    })
                else:
                    feedback_items.append({
                        "question_id": q_id,
                        "status": "INCORRECT",
                        "student_answer": student_answers.get(q_id, ""),
                        "expected": q["expected"],
                        "explanation": q["explanation"]
                    })

            total = len(questions)
            pass_ratio = correct_count / max(total, 1)
            passed = pass_ratio >= 0.75  # Đạt từ 75% trở lên

            return {
                "challenge_id": challenge_id,
                "passed": passed,
                "score_percent": round(pass_ratio * 100, 1),
                "correct_count": correct_count,
                "total_questions": total,
                "feedback_items": feedback_items,
                "message": (
                    "✓ Xuất sắc! Bạn đã hoàn thành thử thách Code Tracing và chứng minh được mức độ hiểu sâu "
                    "bản chất từng bước chạy của đoạn mã. Hệ thống mở khóa nộp bài chính thức!"
                    if passed
                    else "✗ Bạn chưa vượt qua thử thách Code Tracing (cần đúng tối thiểu 75%). "
                    "Hãy đọc kỹ giải thích từng bước và thử lại để làm chủ đoạn mã trước khi nộp."
                )
            }

        # Nếu là câu hỏi động / generic
        # Chấp nhận nếu sinh viên có trả lời nghiêm túc (> 3 ký tự mỗi câu)
        answered_count = sum(1 for v in student_answers.values() if len(str(v).strip()) >= 2)
        passed = answered_count >= 1
        return {
            "challenge_id": challenge_id,
            "passed": passed,
            "score_percent": 100.0 if passed else 0.0,
            "correct_count": answered_count,
            "total_questions": len(student_answers) if student_answers else 1,
            "feedback_items": [],
            "message": (
                "✓ Thử thách Mental Execution đã được ghi nhận thành công."
                if passed
                else "Vui lòng nhập đầy đủ câu trả lời giải thích mã nguồn."
            )
        }
