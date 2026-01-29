"""Telegram command and message handlers for AI²"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from ..config import Settings

logger = logging.getLogger(__name__)


def setup_handlers(app: Application, session_manager, settings: Settings) -> None:
    """Setup all bot handlers"""
    
    # Initialize ClaudeBrain
    from ..core.brain import ClaudeBrain
    brain = ClaudeBrain(settings)

    # Command handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("new", cmd_new))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("open", cmd_open))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("switch", cmd_switch))
    app.add_handler(CommandHandler("summary", cmd_summary))
    app.add_handler(CommandHandler("interval", cmd_interval))

    # Callback query handler for inline buttons
    app.add_handler(CallbackQueryHandler(handle_callback))

    # File handler
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    
    # Add free chat handler (TEXT & ~COMMAND)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Store session_manager, settings, and brain in app context
    app.bot_data["session_manager"] = session_manager
    app.bot_data["settings"] = settings
    app.bot_data["brain"] = brain


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command"""
    import socket
    hostname = socket.gethostname()
    
    welcome_msg = f"""
*Welcome to AI² - The Silent Manager* 🤖
Running on: `{hostname}`

I am your autonomous development manager. You can talk to me naturally!

**Examples:**
• "Write a snake game" (New Project)
• "Switch to calculator" (Switch Project)
• "What have I done?" (List Projects)
• "Stop everything" (Emergency Stop)

**Commands:**
/new, /list, /switch, /open, /summary, /status, /stop
"""
    await update.message.reply_text(welcome_msg, parse_mode="Markdown")


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command"""
    await cmd_start(update, context)


async def cmd_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /new command to start a new project
    
    Format: /new [requirement] [optional: /path/to/folder]
    """
    logger.info(f"Received /new command from user {update.effective_user.id}")

    # Parse arguments: requirement + optional path
    args = context.args if context.args else []
    
    # Check if last argument looks like a path
    project_dir = None
    requirement_parts = []
    
    for arg in args:
        if arg.startswith("/") or arg.startswith("~") or arg.startswith("./"):
            project_dir = arg
        else:
            requirement_parts.append(arg)
    
    requirement = " ".join(requirement_parts) if requirement_parts else None

    if not requirement:
        await update.message.reply_text(
            "请提供项目需求\n\n"
            "格式: /new [需求描述] [可选: 保存路径]\n\n"
            "示例:\n"
            "/new 写一个贪吃蛇游戏\n"
            "/new 写一个计算器 ~/projects/calculator",
        )
        return

    logger.info(f"Starting new project with requirement: {requirement[:100]}...")
    
    # If project dir is provided in args, start immediately
    if project_dir:
        # Expand ~ to home directory
        import os
        if project_dir.startswith("~"):
            project_dir = os.path.expanduser(project_dir)
        
        await start_project_session(update, context, requirement, project_dir)
    else:
        # Ask for project path interactively
        context.user_data["awaiting_project_path"] = True
        context.user_data["pending_requirement"] = requirement
        
        await update.message.reply_text(
            "💾 *请选择代码保存位置*\n\n"
            "你可以用自然语言说出来即可\n"
            "(例如: `放在桌面上`, `默认路径`, `~/dev/my_project`)",
            parse_mode="Markdown"
        )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /status command"""
    session_manager = context.bot_data.get("session_manager")

    if session_manager:
        status = await session_manager.get_session_status(update.effective_chat.id)
        if status:
            await update.message.reply_text(status, parse_mode="Markdown")
        else:
            await update.message.reply_text(
                "No active session found. Start a new project with `/new`",
                parse_mode="Markdown",
            )
    else:
        await update.message.reply_text("⚠️ Session manager not initialized.")


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stop command - emergency stop"""
    session_manager = context.bot_data.get("session_manager")

    if session_manager:
        await session_manager.stop_session(update.effective_chat.id)
        await update.message.reply_text(
            "🛑 *Emergency Stop Triggered*\n\n"
            "All background tasks have been terminated.\n"
            "Use `/status` to check the final state.",
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text("⚠️ Session manager not initialized.")


async def cmd_interval(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /interval command to change standup interval"""
    settings = context.bot_data.get("settings")

    if not context.args:
        current = settings.standup_interval_minutes if settings else 60
        await update.message.reply_text(
            f"Current standup interval: *{current} minutes*\n\n"
            f"Usage: `/interval [minutes]`\n"
            f"Example: `/interval 30`",
            parse_mode="Markdown",
        )
        return

    try:
        new_interval = int(context.args[0])
        if new_interval < 5:
            await update.message.reply_text("⚠️ Minimum interval is 5 minutes.")
            return
        if new_interval > 240:
            await update.message.reply_text("⚠️ Maximum interval is 240 minutes.")
            return

        # Update the session interval
        session_manager = context.bot_data.get("session_manager")
        if session_manager:
            await session_manager.set_interval(update.effective_chat.id, new_interval)

        await update.message.reply_text(
            f"✅ Standup interval updated to *{new_interval} minutes*",
            parse_mode="Markdown",
        )
    except ValueError:
        await update.message.reply_text("⚠️ Please provide a valid number.")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard button callbacks"""
    query = update.callback_query
    await query.answer()

    session_manager = context.bot_data.get("session_manager")
    data = query.data

    if not session_manager:
        await query.edit_message_text("⚠️ Session manager not initialized.")
        return

    # Parse callback data format: action:session_id:extra_data
    parts = data.split(":")
    action = parts[0]

    logger.info(f"Callback received: {action}")
    
    try:
        if action == "approve":
            await query.edit_message_text(
                "✅ *Plan Approved*\n\n_Starting development..._",
                parse_mode="Markdown",
            )
            await session_manager.handle_user_response(
                chat_id=update.effective_chat.id,
                response="approve",
            )

        elif action == "modify":
            await query.edit_message_text(
                "📝 Please describe the changes you'd like to make:",
                parse_mode="Markdown",
            )
            # Set context to expect modification input
            context.user_data["awaiting_modification"] = True

        elif action == "continue":
            await query.edit_message_text(
                "▶️ *Continuing development...*",
                parse_mode="Markdown",
            )
            await session_manager.handle_user_response(
                chat_id=update.effective_chat.id,
                response="continue",
            )

        elif action == "terminate":
            await query.edit_message_text(
                "🛑 *Project Terminated*\n\nThank you for using AI²!",
                parse_mode="Markdown",
            )
            await session_manager.stop_session(update.effective_chat.id)

        elif action == "next_milestone":
            await query.edit_message_text(
                "➡️ *Moving to next milestone...*",
                parse_mode="Markdown",
            )
            await session_manager.handle_user_response(
                chat_id=update.effective_chat.id,
                response="next_milestone",
            )
            
    except Exception as e:
        logger.error(f"Error handling callback {action}: {e}", exc_info=True)
        await query.message.reply_text(
            f"❌ Error processing action: {str(e)}",
            parse_mode="Markdown"
        )


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle document/file uploads"""
    document = update.message.document
    allowed_extensions = {".txt", ".py", ".md"}

    # Check file extension
    file_name = document.file_name or "unknown"
    extension = "." + file_name.split(".")[-1] if "." in file_name else ""

    if extension.lower() not in allowed_extensions:
        await update.message.reply_text(
            f"⚠️ Unsupported file type: `{extension}`\n\n"
            f"Supported types: {', '.join(allowed_extensions)}",
            parse_mode="Markdown",
        )
        return

    # Download file
    file = await context.bot.get_file(document.file_id)
    file_content = await file.download_as_bytearray()

    try:
        content = file_content.decode("utf-8")
    except UnicodeDecodeError:
        await update.message.reply_text("⚠️ Unable to read file. Please ensure it's UTF-8 encoded.")
        return

    # Add to session context
    session_manager = context.bot_data.get("session_manager")
    if session_manager:
        await session_manager.add_context_file(
            chat_id=update.effective_chat.id,
            filename=file_name,
            content=content,
        )
        await update.message.reply_text(
            f"✅ File `{file_name}` added to project context.",
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text("⚠️ Session manager not initialized.")


def create_approval_keyboard() -> InlineKeyboardMarkup:
    """Create inline keyboard for plan approval"""
    keyboard = [
        [
            InlineKeyboardButton("✅ 批准", callback_data="approve"),
            InlineKeyboardButton("📝 修改", callback_data="modify"),
        ],
        [
            InlineKeyboardButton("❌ 终止", callback_data="terminate"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_milestone_keyboard() -> InlineKeyboardMarkup:
    """Create inline keyboard for milestone completion"""
    keyboard = [
        [
            InlineKeyboardButton("➡️ 进入下一阶段", callback_data="next_milestone"),
        ],
        [
            InlineKeyboardButton("📝 修改", callback_data="modify"),
            InlineKeyboardButton("❌ 终止", callback_data="terminate"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def create_standup_keyboard() -> InlineKeyboardMarkup:
    """Create inline keyboard for standup meeting"""
    keyboard = [
        [
            InlineKeyboardButton("▶️ 继续执行", callback_data="continue"),
        ],
        [
            InlineKeyboardButton("📝 修改方向", callback_data="modify"),
            InlineKeyboardButton("❌ 终止", callback_data="terminate"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle text messages using ClaudeBrain.
    
    This is the new "Smart Claude Brain" architecture where all messages
    go directly to Claude, who decides what actions to take.
    """
    if not update.message or not update.message.text:
        return

    # Ignore commands
    if update.message.text.startswith("/"):
        return

    user_message = update.message.text
    chat_id = update.effective_chat.id
    
    logger.info(f"Received message from {update.effective_user.id}: {user_message[:50]}...")

    # Get brain and session manager
    brain = context.bot_data.get("brain")
    session_manager = context.bot_data.get("session_manager")
    
    if not brain:
        await update.message.reply_text("❌ AI Brain not initialized. Please restart the bot.")
        return

    # Show typing status
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    
    # Get active project state if any
    active_project = None
    if session_manager:
        session = session_manager._sessions.get(chat_id)
        if session:
            active_project = session.get("state", {})
    
    # Process message through ClaudeBrain
    try:
        response = await brain.process_message(
            chat_id=chat_id,
            user_message=user_message,
            active_project=active_project
        )
        
        # Send text response to user
        if response.text:
            # Split long messages for Telegram's 4096 char limit
            text = response.text
            while text:
                chunk = text[:4000]
                text = text[4000:]
                await update.message.reply_text(chunk)
        
        # Execute action if present
        if response.action:
            await _execute_brain_action(
                update, context, 
                response.action, 
                response.action_args or {}
            )
            
    except Exception as e:
        logger.error(f"Brain processing error: {e}", exc_info=True)
        await update.message.reply_text(f"抱歉，我遇到了一点问题: {str(e)[:200]}")


async def _execute_brain_action(
    update: Update, 
    context: ContextTypes.DEFAULT_TYPE,
    action: str,
    args: dict
) -> None:
    """Execute an action decided by ClaudeBrain"""
    session_manager = context.bot_data.get("session_manager")
    chat_id = update.effective_chat.id
    
    logger.info(f"Executing brain action: {action} with args: {args}")
    
    if action == "START_PROJECT":
        requirement = args.get("requirement", "")
        if not requirement:
            await update.message.reply_text("❓ 我没完全明白你想做什么，能再说详细一点吗？")
            return
        
        # Start project with default path (no interactive asking)
        await start_project_session(update, context, requirement, project_dir=None)
        
    elif action == "MODIFY_PROJECT":
        change = args.get("change", "")
        if not session_manager:
            await update.message.reply_text("❌ 没有活动项目可以修改。要不要先开始一个新项目？")
            return
        
        session = session_manager._sessions.get(chat_id)
        if not session:
            await update.message.reply_text("❌ 没有活动项目。说点你想开发的东西吧！")
            return
        
        # Send modification to session manager
        await update.message.reply_text("🔄 好的，我来调整一下...")
        await session_manager.handle_user_response(
            chat_id=chat_id,
            response=f"modify:{change}"
        )
        
    elif action == "STOP_PROJECT":
        if session_manager:
            await session_manager.stop_session(chat_id)
            await update.message.reply_text("🛑 项目已停止。有什么别的我可以帮你的吗？")
        else:
            await update.message.reply_text("没有正在运行的项目。")
    
    else:
        logger.warning(f"Unknown action: {action}")


async def start_project_session(update, context, requirement, project_dir=None):
    """Helper to start session after gathering inputs"""
    session_manager = context.bot_data.get("session_manager")
    
    status_msg = await update.message.reply_text(
        f"📋 新项目启动\n\n"
        f"需求: {requirement}\n"
        + (f"📁 保存位置: {project_dir}\n" if project_dir else "")
        + f"\n⏳ 正在分析需求并生成开发计划..."
    )

    if session_manager:
        try:
            await session_manager.create_session(
                chat_id=update.effective_chat.id,
                user_id=update.effective_user.id,
                requirements=requirement,
                project_dir=project_dir,
            )
        except Exception as e:
            logger.error(f"Failed to create session: {e}", exc_info=True)
            await update.message.reply_text(f"❌ 项目启动失败: {str(e)[:500]}")
    else:
        await update.message.reply_text("⚠️ Session manager 未初始化")


async def cmd_open(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /open command to open project directory"""
    session_manager = context.bot_data.get("session_manager")
    chat_id = update.effective_chat.id
    
    # Try to find current active session for this chat
    session = session_manager._sessions.get(chat_id) if session_manager else None
    
    # Determine which path to open
    path_to_open = None
    
    if context.args:
        # User specified path
        arg_path = " ".join(context.args)
        path_to_open = arg_path
        # Expand ~
        import os
        if path_to_open.startswith("~"):
            path_to_open = os.path.expanduser(path_to_open)
    elif session:
        # Open current session's project dir
        state = session["state"]
        # Try custom project_dir first, then default projects/id
        path_to_open = state.get("project_dir") 
        if not path_to_open:
            import os
            path_to_open = os.path.join(session_manager.settings.projects_dir, session["session_id"])
    else:
        # Open default projects directory
        import os
        settings = context.bot_data.get("settings")
        path_to_open = settings.projects_dir if settings else "."
        
    try:
        import subprocess
        import os
        
        if not os.path.exists(path_to_open):
            await update.message.reply_text(f"❌ 路径不存在: `{path_to_open}`")
            return
            
        await update.message.reply_text(f"📂 正在打开: `{path_to_open}`...")
        
        # Run system 'open' command (macOS)
        subprocess.Popen(['open', path_to_open])
        
    except Exception as e:
        await update.message.reply_text(f"❌ 打开失败: {str(e)}")


async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all available projects"""
    settings = context.bot_data.get("settings")
    if not settings:
        return

    import os
    import glob
    import json
    from datetime import datetime
    
    # Scan for .ai2_context.json files
    projects_dir = settings.projects_dir
    context_files = glob.glob(os.path.join(projects_dir, "**", ".ai2_context.json"), recursive=True)
    
    if not context_files:
        await update.message.reply_text("📭 暂无项目记录。使用 /new 创建新项目。")
        return
        
    project_list = []
    for cf in context_files:
        try:
            with open(cf, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            project_dir = os.path.dirname(cf)
            dir_name = os.path.basename(project_dir)
            
            # Get info
            req = data.get("requirements", "无描述")
            status = data.get("status", "unknown")
            last_time = data.get("last_standup_time", "")
            
            # Format time
            time_str = ""
            if last_time:
                try:
                    dt = datetime.fromisoformat(last_time)
                    time_str = dt.strftime("%Y-%m-%d %H:%M")
                except:
                    pass
            
            project_list.append({
                "dir": dir_name,
                "req": req[:30] + "..." if len(req) > 30 else req,
                "status": status,
                "time": time_str,
                "path": project_dir
            })
        except:
            continue
            
    # Sort by time desc
    project_list.sort(key=lambda x: x["time"], reverse=True)
    
    msg = "📂 **项目列表**\n\n"
    for p in project_list:
        msg += f"🔹 `{p['dir']}`\n"
        msg += f"   📝 {p['req']}\n"
        msg += f"   🕒 {p['time']} | Status: {p['status']}\n\n"
        
    msg += "使用 `/switch [项目ID]` 切换项目"
    
    await update.message.reply_text(msg, parse_mode="Markdown")


async def cmd_switch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Switch to another project"""
    if not context.args:
        await update.message.reply_text("❌ 请指定项目ID (文件夹名)。\n例如: `/switch 65440...`")
        return
        
    target_id = context.args[0]
    session_manager = context.bot_data.get("session_manager")
    chat_id = update.effective_chat.id
    
    # 1. Try to find the project directory
    import os
    settings = context.bot_data.get("settings")
    target_dir = os.path.join(settings.projects_dir, target_id)
    
    if not os.path.exists(os.path.join(target_dir, ".ai2_context.json")):
        await update.message.reply_text(f"❌ 未找到项目 `{target_id}` 的上下文文件。")
        return
        
    # 2. Save current session if exists
    current_session = session_manager._sessions.get(chat_id)
    if current_session:
        session_manager.save_session_to_disk(chat_id)
        await update.message.reply_text("💾 已保存当前会话进度。")
        
    # 3. Load target session
    success = session_manager.load_session_from_disk(chat_id, target_dir)
    
    if success:
        # Get loaded state for info
        session = session_manager._sessions.get(chat_id)
        state = session["state"]
        milestones = state.get("milestones", [])
        current_idx = state.get("current_milestone_index", 0)
        total = len(milestones)
        
        await update.message.reply_text(
            f"✅ **已切换到项目**: `{target_id}`\n\n"
            f"📝 需求: {state.get('requirements')}\n"
            f"📊 进度: 里程碑 {current_idx}/{total}\n"
            f"📂 路径: `{target_dir}`\n\n"
            f"发送 `/status` 查看详情，或 `/summary` 获取回顾。"
        , parse_mode="Markdown")
    else:
        await update.message.reply_text("❌ 加载失败。上下文文件可能已损坏。")


async def cmd_summary(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Generate summary for current project"""
    session_manager = context.bot_data.get("session_manager")
    chat_id = update.effective_chat.id
    session = session_manager._sessions.get(chat_id)
    
    if not session:
        await update.message.reply_text("⚠️ 当前没有活动项目。")
        return
        
    state = session["state"]
    req = state.get("requirements")
    m_idx = state.get("current_milestone_index", 0)
    milestones = state.get("milestones", [])
    
    # Check if we have LLM
    settings = context.bot_data.get("settings")
    try:
        from ..core.llm import LLMClient
        llm = LLMClient(settings)
        
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        
        prompt = f"""
        请为当前项目生成一个简短的进度回顾（Summary）。
        
        项目需求: {req}
        当前状态: 里程碑 {m_idx}/{len(milestones)} 完成
        
        请总结我们已经做了什么，下一步要做什么。保持简洁，适合开发者快速回顾。
        """
        
        response = llm.create_message(
            system="你是一个敏捷项目经理。",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500
        )
        
        await update.message.reply_text(f"📋 **项目回顾**\n\n{response}", parse_mode="Markdown")
        
    except Exception as e:
        await update.message.reply_text(f"❌ 生成总结失败: {e}")


async def perform_smart_switch(update: Update, context: ContextTypes.DEFAULT_TYPE, keyword: str) -> None:
    """Helper to fuzzy match and switch projects"""
    settings = context.bot_data.get("settings")
    if not settings:
        return

    import os
    import glob
    import json
    
    # Scan projects
    projects_dir = settings.projects_dir
    context_files = glob.glob(os.path.join(projects_dir, "**", ".ai2_context.json"), recursive=True)
    
    matches = []
    keyword = keyword.lower()
    
    for cf in context_files:
        try:
            with open(cf, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            p_req = data.get("requirements", "").lower()
            p_dir = os.path.basename(os.path.dirname(cf)).lower()
            
            # Simple keyword matching
            score = 0
            if keyword == p_dir: score += 100  # Exact ID match
            if keyword in p_dir: score += 50   # Partial ID match
            if keyword in p_req: score += 20   # Req match
            
            if score > 0:
                matches.append((score, os.path.dirname(cf)))
        except:
            continue
            
    matches.sort(key=lambda x: x[0], reverse=True)
    
    if not matches:
        await update.message.reply_text(f"❌ 没有找到与 '{keyword}' 相关的项目。请尝试使用 `/list` 查看所有项目。")
        return
        
    # Pick the best match
    best_match_path = matches[0][1]
    best_match_id = os.path.basename(best_match_path)
    
    # Auto-switch to best match
    # Reuse cmd_switch logic by setting args
    context.args = [best_match_id]
    await cmd_switch(update, context)


