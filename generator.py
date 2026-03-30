"""剧本生成器 - 生成复杂剧本杀案件"""

import os
import json
import re
from typing import Optional
from dotenv import load_dotenv

from colorama import Fore, init

from models import StoryArchive, CaseData, ClueData, ScriptCharacter

load_dotenv()
init(autoreset=True)

from openai import OpenAI


# ============ 模型创建 ============

def create_deepseek_client():
    """创建 DeepSeek 客户端（用于 Reasoner 模型）。"""
    return OpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    )


def create_m2_client():
    """创建 M2-her 客户端（已废弃，保留兼容性）。"""
    return OpenAI(
        api_key=os.getenv("MINIMAX_API_KEY"),
        base_url="https://api.minimaxi.com/v1"
    )


# ============ DeepSeek Reasoner 生成内容 ============

def deepseek_reasoner_generate(prompt: str, client, show_reasoning: bool = False) -> str:
    """使用 DeepSeek Reasoner 生成内容。

    Args:
        prompt: 提示词
        client: DeepSeek 客户端
        show_reasoning: 是否显示思考过程

    Returns:
        最终生成的文本内容
    """
    messages = [{"role": "user", "content": prompt}]

    response = client.chat.completions.create(
        model="deepseek-reasoner",
        messages=messages,
        max_tokens=56 * 1024,  # 56K，最大64K
    )

    # 提取思考过程和最终回答
    reasoning = response.choices[0].message.reasoning_content or ""
    content = response.choices[0].message.content or ""

    if show_reasoning and reasoning:
        print(Fore.YELLOW + f"\n[思考过程]\n{reasoning[:800]}...")

    return content


# ============ 复杂故事生成提示词 ============

CASE_PROMPT_TEMPLATE = """创建一个复杂的剧本杀案件，满足以下要求：

## 1. 案件背景（沉浸式设定）
- 时间地点：具体且有画面感（如：1920s上海租界百乐门、太平洋邮轮头等舱、民国时期上海滩等）
- 社会环境：涉及至少2个社会阶层或利益集团的冲突
- 历史背景：与时代背景紧密关联，有时代特色
- 营造强烈的氛围感和沉浸感

## 2. 受害者设定（立体鲜活的角色）
- 姓名、身份、社会地位、外貌特征
- 与每个嫌疑人的具体关系（不能用"与嫌疑人有矛盾"这种模糊描述）
- 死亡方式和时间（含具体细节）
- 一个隐藏的秘密（死后才被发现）

## 3. 嫌疑人设定（每个角色都是主角）
每个嫌疑人需要包含：
- 姓名、身份、年龄、外貌特征
- 与受害者的具体关系（亲情/爱情/友情/利益）
- 作案动机（深层心理动机，不只是表面理由）
- 隐藏的秘密（与案件相关但玩家不知道）
- 不在场证明（含真假两条，需要推理）
- 人物背景故事（至少3句话的家庭/成长经历）
- 说话风格和性格特点
- 持有或知道的线索
- 所有角色都要有完整的设定，即使不是凶手也要有丰富的故事

## 4. 角色关系网络
- 构建复杂的人物关系图
- 至少3条独立但交叉的故事线
- 角色之间的秘密互相交织
- 表面关系 vs 真实关系的对比
- 包含至少一个双重身份或隐藏身份

## 5. 线索设计（10-15条）
物证类：直接指向凶手但可被栽赃
人证类：证人可能有偏见、说谎或记忆错误
旁证类：需要逻辑推理串联
每条线索都要有完整的故事背景和时间线

重要：前置线索（required_clue_id）设置要合理！
- 最多设置2-3条前置线索，且要符合剧情逻辑
- 每条线索只能有最多1个前置条件
- 不要设置链式前置（不要出现 A需要B，B需要C这种情况）
- 玩家一开始就应该能看到大部分线索（至少10条以上可搜证）

## 6. 结局设计
- 凶手必须能够被推理出（非随机）
- 所有线索在游戏结束时都能串联
- 提供完整的真相叙述（时间线、动机、手法）
- 真相要令人信服，有多重反转

## 7. 输出格式
请以JSON格式输出，包含以下结构：
{{
    "title": "案件名称",
    "background": "详细的故事背景（200字以上）",
    "location": "具体地点",
    "time": "具体时间",
    "victim": {{
        "name": "受害者姓名",
        "identity": "受害者身份",
        "appearance": "外貌特征",
        "relationship_with_suspects": "与每个嫌疑人的关系描述"
    }},
    "true_killer_id": "凶手ID",
    "characters": [
        {{
            "id": "char_1",
            "name": "角色姓名",
            "public_identity": "公开身份",
            "age": "年龄",
            "appearance": "外貌特征",
            "secret": "隐藏秘密（玩家不知道）",
            "backstory": "背景故事（至少3句话）",
            "relationship_with_victim": "与受害者关系",
            "motive": "作案动机（仅凶手有）",
            "alibi": "不在场证明（包含真假两条）",
            "dialogue_style": "说话风格",
            "clue_ids": ["拥有的线索ID"],
            "is_killer": false
        }}
    ],
    "clues": [
        {{
            "id": "clue_1",
            "content": "线索内容",
            "type": "physical/testimony/document",
            "holder_id": "持有者ID（角色或scene）",
            "reveal_to_all": false,
            "required_clue_id": null
        }}
    ],
    "truth": "完整的真相叙述，包括时间线、动机、手法（300字以上）"
}}

请生成JSON格式，只输出JSON，不要其他内容。用中文回复。"""


def generate_murder_case(topic: str, client, max_retries: int = 3) -> dict:
    """使用 DeepSeek Reasoner 生成案件。

    Args:
        topic: 用户输入的主题
        client: DeepSeek 客户端
        max_retries: 最大重试次数

    Returns:
        包含完整案件的字典
    """
    prompt = f"用户想要创建一个以「{topic}」为主题的剧本杀案件。\n\n{CASE_PROMPT_TEMPLATE}"

    for attempt in range(max_retries):
        print(Fore.CYAN + f"\n正在构思复杂案件... (尝试 {attempt + 1}/{max_retries})")
        content = deepseek_reasoner_generate(prompt, client, show_reasoning=True)

        # 尝试多种方式解析 JSON
        # 方法1: 尝试找到 ```json ... ``` 包裹的内容
        json_patterns = [
            r'```json\s*(\{.*\})\s*```',
            r'```\s*(\{.*\})\s*```',
            r'(\{[\s\S]*\})',
        ]

        for pattern in json_patterns:
            json_match = re.search(pattern, content, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group(1) if json_match.lastindex else json_match.group())
                    # 验证必要的字段
                    if "title" in data and "characters" in data:
                        return data
                except (json.JSONDecodeError, Exception) as e:
                    print(Fore.YELLOW + f"模式 {pattern[:20]}... 解析失败: {e}")
                    continue

        print(Fore.RED + f"JSON解析失败 (尝试 {attempt + 1}/{max_retries})")
        print(Fore.YELLOW + f"原始内容片段: {content[max(0, len(content)-500):]}")

    return None


def parse_case_to_models(case_data: dict, topic: str) -> StoryArchive:
    """将生成的JSON数据转换为数据模型。

    Args:
        case_data: 生成的案件JSON数据
        topic: 原始主题

    Returns:
        StoryArchive 对象
    """
    # 转换角色
    characters = []
    for char_dict in case_data.get("characters", []):
        character = ScriptCharacter(
            id=char_dict["id"],
            name=char_dict["name"],
            public_identity=char_dict.get("public_identity", ""),
            secret=char_dict.get("secret", ""),
            is_killer=char_dict.get("is_killer", False),
            clues=char_dict.get("clue_ids", []),
            alibi=char_dict.get("alibi", ""),
            dialogue_style=char_dict.get("dialogue_style", ""),
            backstory=char_dict.get("backstory", ""),
            relationship_with_victim=char_dict.get("relationship_with_victim", ""),
            motive=char_dict.get("motive", ""),
            appearance=char_dict.get("appearance", "")
        )
        characters.append(character)

    # 转换线索
    clues = []
    for clue_dict in case_data.get("clues", []):
        # 清理内容中的截断标记
        raw_content = clue_dict["content"]
        clean_content = raw_content.strip().rstrip("...").rstrip("。").rstrip("，").strip()

        clue = ClueData(
            id=clue_dict["id"],
            content=clean_content,
            type=clue_dict.get("type", "physical"),
            holder_id=clue_dict.get("holder_id", "scene"),
            reveal_to_all=clue_dict.get("reveal_to_all", False),
            required_clue_id=clue_dict.get("required_clue_id")
        )
        clues.append(clue)

    # 转换案件
    victim_data = case_data.get("victim", {})
    case = CaseData(
        title=case_data.get("title", "未命名案件"),
        background=case_data.get("background", ""),
        victim=victim_data.get("name", "未知"),
        crime=f"{victim_data.get('name', '受害者')}被害",
        true_killer=case_data.get("true_killer_id", ""),
        motive="详见真相",
        location=case_data.get("location", ""),
        time=case_data.get("time", "")
    )

    # 创建存档
    archive = StoryArchive(
        id=StoryArchive.generate_id(),
        created_at=StoryArchive.generate_timestamp(),
        topic=topic,
        title=case_data.get("title", "未命名案件"),
        case=case,
        characters=characters,
        clues=clues,
        story_content=case_data.get("truth", "")
    )

    return archive


# ============ 存档管理 ============

STORIES_DIR = os.path.join(os.path.dirname(__file__), "stories")


def ensure_stories_dir():
    """确保存档目录存在"""
    if not os.path.exists(STORIES_DIR):
        os.makedirs(STORIES_DIR)


def save_story(archive: StoryArchive) -> str:
    """保存故事到 JSON 文件。

    Args:
        archive: StoryArchive 对象

    Returns:
        存档文件路径
    """
    ensure_stories_dir()
    file_path = os.path.join(STORIES_DIR, f"{archive.id}.json")

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(archive.to_dict(), f, ensure_ascii=False, indent=2)

    print(Fore.GREEN + f"故事已保存: {file_path}")
    return file_path


def load_story(story_id: str) -> Optional[StoryArchive]:
    """加载故事存档。

    Args:
        story_id: 存档ID

    Returns:
        StoryArchive 对象，或 None
    """
    file_path = os.path.join(STORIES_DIR, f"{story_id}.json")

    if not os.path.exists(file_path):
        print(Fore.RED + f"存档不存在: {story_id}")
        return None

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return StoryArchive.from_dict(data)
    except Exception as e:
        print(Fore.RED + f"加载存档失败: {e}")
        return None


def list_stories() -> list[dict]:
    """列出所有故事存档。

    Returns:
        存档信息列表
    """
    ensure_stories_dir()
    stories = []
    seen_ids = set()

    for filename in os.listdir(STORIES_DIR):
        if filename.endswith(".json"):
            story_id = filename[:-5]
            archive = load_story(story_id)
            if archive and archive.id not in seen_ids:
                seen_ids.add(archive.id)
                stories.append({
                    "id": archive.id,
                    "title": archive.title,
                    "topic": archive.topic,
                    "created_at": archive.created_at,
                    "num_characters": len(archive.characters)
                })

    return sorted(stories, key=lambda x: x["created_at"], reverse=True)


def delete_story(story_id: str) -> bool:
    """删除故事存档。

    Args:
        story_id: 存档ID

    Returns:
        是否删除成功
    """
    file_path = os.path.join(STORIES_DIR, f"{story_id}.json")

    if not os.path.exists(file_path):
        print(Fore.RED + f"存档不存在: {story_id}")
        return False

    try:
        os.remove(file_path)
        print(Fore.GREEN + f"已删除存档: {story_id}")
        return True
    except Exception as e:
        print(Fore.RED + f"删除失败: {e}")
        return False
