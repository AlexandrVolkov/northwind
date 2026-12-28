# C89. Аудит намеренных поломок

Всего 267 проверок. Для 246 найдены ссылки на повтор C#. Открытых строк — 0.

Сначала учитывается буквальный путь к одноимённой фикстуре в C#, затем общая запись реестра. Прочерк означает, что связь нужно проверить вручную. Открытая строка не доказывает отсутствия исторических проверок.

Для строк с адресами [тест](../tests/test_native_mutations.py) сначала воспроизводит эталон, затем меняет один операнд в памяти Unicorn и требует отличия результата. Ошибка выполнения не считается обнаружением. Для verify_sound сдвиг на 9 вместо 8 обязан дать расхождение с конвертером на WORK.FX, звук 18, значение 52. Для menu_button_hover проверяется точное расхождение кадров 254 и 255, для menu_orb — смена фазы с 3 на 2 при прежних остальных полях. Запуск через `NORTHWIND_GAME="$GAME" python -m unittest discover -s tests -p test_native_mutations.py`.

У C27 отмечены встроенные сравнения вариантов модели. Они не заменяют отдельную проверку чувствительности C# к ошибкам. Для 18659 и 73F5 замены операндов входят в генераторы. В таблице достаточна одна обнаруженная поломка на генератор. Отдельная проверка повтора C# отмечена там, где изменялся его вход.

Для отметок C# [скрипт](../tools/replay_mutations.py) сначала запускает штатные методы сравнения с исходными данными. Затем во временном проекте он меняет один бит выбранного входа в указанной части выборки или во всех сценариях, если ограничение не задано. Эталонные хэши остаются прежними. Учитывается только отказ TestRunner.Check. Проверка измеряет чувствительность набора в целом. Она не утверждает, что каждый сценарий зависит от этого бита.

После сборки и импорта проекта выполнить `python tools/replay_mutations.py --godot /путь/к/godot`.

Для C144/C145/C147 выполнить `python tools/world_fixture_mutations.py /путь/к/godot --project /путь/к/собранному/проекту`. Четыре эталона сначала обязаны пройти. Затем меняется одно ожидаемое поле и требуется отказ именно соответствующего сравнения. Это проверка чувствительности потребителя C#, а не поломка машинного кода оригинала.

Повторить инвентаризацию через `python tools/sabotage_audit.py > docs/sabotage-audit.md`.

Дополнительный сценарный генератор C112 вне инвентаря `verify_*.py`: [make_player_group_oracle](../tools/make_player_group_oracle.py), [PlayerGroupOracleChecks](../tests/PlayerGroupOracleChecks.cs), [три валидные поломки / 144 снимка](../tests/test_player_group_oracle.py).

Дополнительный генератор C121 вне инвентаря `verify_*.py`: [campaign_start_oracle](../tools/campaign_start_oracle.py), [CampaignStartChecks](../tests/CampaignStartChecks.cs), [две валидные поломки](../tests/test_campaign_start.py).

Дополнительный сценарный генератор C115 вне инвентаря `verify_*.py`: [make_container_world_oracle](../tools/make_container_world_oracle.py), [ContainerWorldChecks](../tests/ContainerWorldChecks.cs), [три валидные поломки / 900 кадров](../tests/test_container_world.py).

| Генератор | Связанный тест C# | Проверка |
|---|---|---|
| [verify_absent_player_world](../tools/verify_absent_player_world.py) | [AbsentPlayerChecks](../tests/AbsentPlayerChecks.cs), [AbsentSettlementReplayChecks](../tests/AbsentSettlementReplayChecks.cs) | Unicorn: 3 валидные поломки оплаты/допуска постройки; 14×800h настоящих шагов, исходы ИИ игрока с замком и без; [test_absent_player_world](../tests/test_absent_player_world.py) |
| [verify_ai_census](../tools/verify_ai_census.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | C# previous_gold XOR 1 |
| [verify_ai_economy](../tools/verify_ai_economy.py) | [OriginalAiEconomyChecks](../tests/OriginalAiEconomyChecks.cs) | C# seed XOR 1 |
| [verify_ai_formations](../tools/verify_ai_formations.py) | [OriginalAiFormationChecks](../tests/OriginalAiFormationChecks.cs) | C# salt XOR 1 |
| [verify_ai_garrison](../tools/verify_ai_garrison.py) | [OriginalAiGarrisonChecks](../tests/OriginalAiGarrisonChecks.cs) | Unicorn 209B6, 01 → 00 |
| [verify_ai_init](../tools/verify_ai_init.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | Unicorn 1E554, 00 → 01 |
| [verify_ai_maps](../tools/verify_ai_maps.py) | [AiMapsChecks](../tests/AiMapsChecks.cs) | Unicorn: 2 валидные поломки (туман не открывается в конце шага 72B3 и на первом ходу 81D9); карты 1–10 по 15000 обновлений; [test_ai_maps](../tests/test_ai_maps.py) |
| [verify_ai_military](../tools/verify_ai_military.py) | [OriginalAiMilitaryChecks](../tests/OriginalAiMilitaryChecks.cs) | C# random XOR 1 |
| [verify_ai_orders](../tools/verify_ai_orders.py) | [OriginalAiOrderChecks](../tests/OriginalAiOrderChecks.cs) | C# seed XOR 1 |
| [verify_ai_plans](../tools/verify_ai_plans.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | C# flags XOR 1 (первые 100) |
| [verify_ai_research](../tools/verify_ai_research.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | C# random XOR 1 |
| [verify_ai_squad_states](../tools/verify_ai_squad_states.py) | [OriginalAiSquadStateChecks](../tests/OriginalAiSquadStateChecks.cs) | Unicorn 1F0D1, CD → C9 |
| [verify_ai_squad_steps](../tools/verify_ai_squad_steps.py) | [OriginalAiSquadStepChecks](../tests/OriginalAiSquadStepChecks.cs) | C# salt XOR 1 |
| [verify_ai_squads](../tools/verify_ai_squads.py) | [OriginalAiSquadChecks](../tests/OriginalAiSquadChecks.cs) | C# salt XOR 1 |
| [verify_ai_turn](../tools/verify_ai_turn.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | C# turn XOR 1 (первые 100) |
| [verify_ai_upkeep](../tools/verify_ai_upkeep.py) | [OriginalAiChecks](../tests/OriginalAiChecks.cs) | C# flags XOR 1 |
| [verify_ai_visibility_filter](../tools/verify_ai_visibility_filter.py) | — | Unicorn 2057E, 20 → 21 |
| [verify_ai_workers](../tools/verify_ai_workers.py) | [OriginalAiWorkerChecks](../tests/OriginalAiWorkerChecks.cs) | C# salt XOR 1 |
| [verify_ambient_classes](../tools/verify_ambient_classes.py) | [OriginalAmbientWeightsChecks](../tests/OriginalAmbientWeightsChecks.cs) | Unicorn 14886, 07 → 03 |
| [verify_ambient_weights](../tools/verify_ambient_weights.py) | [OriginalAmbientWeightsChecks](../tests/OriginalAmbientWeightsChecks.cs) | Unicorn 149B1, 0E → 0D |
| [verify_army01_effects](../tools/verify_army01_effects.py) | [OriginalArmy01EffectChecks](../tests/OriginalArmy01EffectChecks.cs) | C# tick XOR 1 |
| [verify_arrow](../tools/verify_arrow.py) | [OriginalArrowChecks](../tests/OriginalArrowChecks.cs) | Unicorn 9A45, 04 → 05 |
| [verify_attack](../tools/verify_attack.py) | [OriginalAttackChecks](../tests/OriginalAttackChecks.cs) | Unicorn 8BB0, 05 → 06 |
| [verify_audio_interrupt](../tools/verify_audio_interrupt.py) | [OriginalAudioInterruptChecks](../tests/OriginalAudioInterruptChecks.cs) | Unicorn 142B2, 01 → 00 |
| [verify_block16](../tools/verify_block16.py) | [OriginalPixelDispatchChecks](../tests/OriginalPixelDispatchChecks.cs) | Unicorn 16A91, E2 → E6 |
| [verify_block16_caller](../tools/verify_block16_caller.py) | [OriginalPixelDispatchChecks](../tests/OriginalPixelDispatchChecks.cs) | Unicorn 176ED, C5 → C1 |
| [verify_block16_loops](../tools/verify_block16_loops.py) | [OriginalPixelLoopsChecks](../tests/OriginalPixelLoopsChecks.cs) | Unicorn 176D1, FF → FE |
| [verify_block16_row_step](../tools/verify_block16_row_step.py) | [OriginalPixelDispatchChecks](../tests/OriginalPixelDispatchChecks.cs) | Unicorn 17706, 51 → 55 и 17783 (direct) |
| [verify_build_events](../tools/verify_build_events.py) | [BuildEventsChecks](../tests/BuildEventsChecks.cs) | Unicorn: 2 валидные поломки AFDB (вызов A6AE убран, вид события 2 вместо 1); 3×1020 обновлений карты 1; [test_build_events](../tests/test_build_events.py) |
| [verify_buildcheck](../tools/verify_buildcheck.py) | [OriginalBuildCheckChecks](../tests/OriginalBuildCheckChecks.cs) | C# hook XOR 1 (первые 100) |
| [verify_builder](../tools/verify_builder.py) | [OriginalBuilderChecks](../tests/OriginalBuilderChecks.cs), [OriginalPlacementEntriesChecks](../tests/OriginalPlacementEntriesChecks.cs), [SpriteRendererChecks](../tests/SpriteRendererChecks.cs) | C# fail_create XOR 1 (первые 100) |
| [verify_building_calls](../tools/verify_building_calls.py) | — | Unicorn B343, обнуление маски DAT+40 при смене владельца |
| [verify_building_dispatch](../tools/verify_building_dispatch.py) | [OriginalBuildingDispatchChecks](../tests/OriginalBuildingDispatchChecks.cs) | Unicorn C8A2, 40 → 41 |
| [verify_building_effect_services](../tools/verify_building_effect_services.py) | [BuildingEffectServiceChecks](../tests/BuildingEffectServiceChecks.cs) | Unicorn D799, 01 → 00 |
| [verify_building_frames](../tools/verify_building_frames.py) | [OriginalBuildingFramesChecks](../tests/OriginalBuildingFramesChecks.cs) | C# frame_off XOR 1 |
| [verify_building_kernel](../tools/verify_building_kernel.py) | [OriginalBuildingChecks](../tests/OriginalBuildingChecks.cs) | Unicorn BE29, E0 → F0 |
| [verify_building_lifecycle](../tools/verify_building_lifecycle.py) | [OriginalLifecycleChecks](../tests/OriginalLifecycleChecks.cs) | Unicorn C8CE, 03 → 02 |
| [verify_building_scripts](../tools/verify_building_scripts.py) | [OriginalBuildingScriptChecks](../tests/OriginalBuildingScriptChecks.cs) | C# seed XOR 1 |
| [verify_building_services](../tools/verify_building_services.py) | [BuildingServicesChecks](../tests/BuildingServicesChecks.cs) | Unicorn 8149, 28 → 29 |
| [verify_burn](../tools/verify_burn.py) | [OriginalBurnChecks](../tests/OriginalBurnChecks.cs) | C# f06 XOR 1 |
| [verify_c27_ascii_byte](../tools/verify_c27_ascii_byte.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | Unicorn 15D2, 61 → 62 |
| [verify_c27_ascii_case](../tools/verify_c27_ascii_case.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_digits](../tools/verify_c27_digits.py) | — | LE:1 XOR 1 в 14AB, 1547, 14F7, 1596 |
| [verify_c27_exit](../tools/verify_c27_exit.py) | [OriginalRuntimeExitChecks](../tests/OriginalRuntimeExitChecks.cs) | Unicorn 489, FF → FE |
| [verify_c27_extenders](../tools/verify_c27_extenders.py) | [OriginalExtenderChecks](../tests/OriginalExtenderChecks.cs) | Unicorn 249, FC → F8 |
| [verify_c27_fixed_format](../tools/verify_c27_fixed_format.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_char](../tools/verify_c27_format_char.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_decimal](../tools/verify_c27_format_decimal.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_fixed](../tools/verify_c27_format_fixed.py) | [OriginalFormatFixedChecks](../tests/OriginalFormatFixedChecks.cs) | Unicorn 14AB, 30 → 31 |
| [verify_c27_format_hex](../tools/verify_c27_format_hex.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_literal](../tools/verify_c27_format_literal.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_octal](../tools/verify_c27_format_octal.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_pointer](../tools/verify_c27_format_pointer.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_string](../tools/verify_c27_format_string.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_format_unsigned](../tools/verify_c27_format_unsigned.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_hex_format](../tools/verify_c27_hex_format.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_legacy_radix](../tools/verify_c27_legacy_radix.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_radix](../tools/verify_c27_radix.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_signed_radix](../tools/verify_c27_signed_radix.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_startup](../tools/verify_c27_startup.py) | [OriginalStartupChecks](../tests/OriginalStartupChecks.cs) | Unicorn 390, F0 → F1 |
| [verify_c27_strings](../tools/verify_c27_strings.py) | [OriginalStringBoundsChecks](../tests/OriginalStringBoundsChecks.cs) | встроенная проверка модели |
| [verify_c27_watcom_banner](../tools/verify_c27_watcom_banner.py) | — | LE:1 XOR 1 в 1CD, 1CE, 242, 246 |
| [verify_callback_loops](../tools/verify_callback_loops.py) | [OriginalCallbackLoopsChecks](../tests/OriginalCallbackLoopsChecks.cs) | Unicorn E567, 1E → 3C |
| [verify_camp](../tools/verify_camp.py) | [OriginalCampChecks](../tests/OriginalCampChecks.cs) | C# timer XOR 1 (первые 100) |
| [verify_campaign_arrival](../tools/verify_campaign_arrival.py) | [OriginalCampaignChecks](../tests/OriginalCampaignChecks.cs) | Unicorn 107B9, 20 → 21 |
| [verify_campaign_arrive](../tools/verify_campaign_arrive.py) | [OriginalCampaignArriveChecks](../tests/OriginalCampaignArriveChecks.cs) | C# seed XOR 1 |
| [verify_campaign_audio](../tools/verify_campaign_audio.py) | — | Unicorn 1CC0C, EBX=2 при вызове микшера |
| [verify_campaign_catchup](../tools/verify_campaign_catchup.py) | [OriginalCampaignCatchupChecks](../tests/OriginalCampaignCatchupChecks.cs) | C# seed XOR 1 |
| [verify_campaign_endings](../tools/verify_campaign_endings.py) | [CampaignEndingChecks](../tests/CampaignEndingChecks.cs) | Unicorn: 6 поломок условий кампании, 135 региональных / 216 лидерских / 144 выходных случаев; [test_campaign_endings](../tests/test_campaign_endings.py) |
| [verify_campaign_flagfit](../tools/verify_campaign_flagfit.py) | [OriginalCampaignFlagFitChecks](../tests/OriginalCampaignFlagFitChecks.cs) | C# recs[].x XOR 1 |
| [verify_campaign_hour](../tools/verify_campaign_hour.py) | [CampaignHourChecks](../tests/CampaignHourChecks.cs) | C# campaign-hour: XOR 1 первого байта ожидаемого хеша, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py) |
| [verify_campaign_leaders](../tools/verify_campaign_leaders.py) | [OriginalCampaignLeaderFramesChecks](../tests/OriginalCampaignLeaderFramesChecks.cs) | Unicorn 1A67B, 10 → 11 |
| [verify_campaign_losses](../tools/verify_campaign_losses.py) | [OriginalCampaignLossChecks](../tests/OriginalCampaignLossChecks.cs) | C# population XOR 1 |
| [verify_campaign_map_input](../tools/verify_campaign_map_input.py) | [CampaignMapInputChecks](../tests/CampaignMapInputChecks.cs) | Unicorn: 3 поломки кнопок/закрытия, реальные косвенные вызовы и 96 кадров; [test_campaign_map_input](../tests/test_campaign_map_input.py) |
| [verify_campaign_mapinit](../tools/verify_campaign_mapinit.py) | [OriginalCampaignMapInitChecks](../tests/OriginalCampaignMapInitChecks.cs) | C# seed XOR 1 |
| [verify_campaign_marks](../tools/verify_campaign_marks.py) | [OriginalCampaignMarksChecks](../tests/OriginalCampaignMarksChecks.cs) | Unicorn 1A566, 80 → 81 |
| [verify_campaign_mission_areas](../tools/verify_campaign_mission_areas.py) | — | Unicorn: пропуск 26C6 ломает все 12 миссий; [test_campaign_mission_areas_unicorn](../tests/test_campaign_mission_areas_unicorn.py) |
| [verify_campaign_regions](../tools/verify_campaign_regions.py) | [OriginalCampaignRegionChecks](../tests/OriginalCampaignRegionChecks.cs) | C# seed XOR 1 |
| [verify_campaign_revisit](../tools/verify_campaign_revisit.py) | [CampaignRevisitChecks](../tests/CampaignRevisitChecks.cs) | Unicorn: 3 поломки записи/чтения трёх карт и снимка региона; [test_campaign_revisit](../tests/test_campaign_revisit.py) |
| [verify_campaign_roles](../tools/verify_campaign_roles.py) | [CampaignRolesChecks](../tests/CampaignRolesChecks.cs) | Unicorn 110DA, 01 → 00 |
| [verify_campaign_slot](../tools/verify_campaign_slot.py) | [OriginalCampaignSlotChecks](../tests/OriginalCampaignSlotChecks.cs) | C# seed XOR 1 |
| [verify_campaign_time](../tools/verify_campaign_time.py) | [CampaignTimeChecks](../tests/CampaignTimeChecks.cs) | Unicorn: 3 валидные поломки фазы/разрядности/первых шагов; 30 случаев настоящей загрузки и 11087; [test_campaign_time](../tests/test_campaign_time.py) |
| [verify_campaign_totals](../tools/verify_campaign_totals.py) | [OriginalCampaignTotalsChecks](../tests/OriginalCampaignTotalsChecks.cs) | Unicorn 1A3F4, 01 → 00 |
| [verify_campaign_transfer](../tools/verify_campaign_transfer.py) | [OriginalCampaignTransferChecks](../tests/OriginalCampaignTransferChecks.cs) | C# seed XOR 1 |
| [verify_campaign_transitions](../tools/verify_campaign_transitions.py) | [OriginalCampaignTransitionsChecks](../tests/OriginalCampaignTransitionsChecks.cs) | Unicorn 18936, 04 → 05 |
| [verify_campaign_widgets](../tools/verify_campaign_widgets.py) | [OriginalCampaignWidgetChecks](../tests/OriginalCampaignWidgetChecks.cs) | C# flag XOR 1 |
| [verify_campaign_window_assets](../tools/verify_campaign_window_assets.py) | — | Unicorn 19481, шаг 639 вместо 640 |
| [verify_campaign_windows](../tools/verify_campaign_windows.py) | [OriginalCampaignWindowsChecks](../tests/OriginalCampaignWindowsChecks.cs) | Unicorn 1A8D7, 02 → 03 |
| [verify_capture_cursor](../tools/verify_capture_cursor.py) | [CaptureCursorChecks](../tests/CaptureCursorChecks.cs) | Unicorn: 8 поломок диапазонов, привязок и классификации цели; [test_capture_cursor](../tests/test_capture_cursor.py) |
| [verify_carrier_986](../tools/verify_carrier_986.py) | [OriginalCarrierChecks](../tests/OriginalCarrierChecks.cs) | C# f14 XOR 1 |
| [verify_carrier_bd1](../tools/verify_carrier_bd1.py) | [OriginalHordeCarrierChecks](../tests/OriginalHordeCarrierChecks.cs) | C# f14 XOR 1 |
| [verify_carrier_prologue](../tools/verify_carrier_prologue.py) | [CarrierPrologueChecks](../tests/CarrierPrologueChecks.cs) | Unicorn: 16 поломок четырёх WRK-прологов/возвратов; [test_carrier_prologue](../tests/test_carrier_prologue.py) |
| [verify_catapult](../tools/verify_catapult.py) | [OriginalCatapultChecks](../tests/OriginalCatapultChecks.cs) | Unicorn D70B, 08 → 09 |
| [verify_cfac_calls](../tools/verify_cfac_calls.py) | [CfacCallsChecks](../tests/CfacCallsChecks.cs) | Unicorn ARMY__00.WRK+8C5 03 → 00 (AX=0) |
| [verify_clipped_rows](../tools/verify_clipped_rows.py) | [OriginalClippedRowsChecks](../tests/OriginalClippedRowsChecks.cs) | Unicorn 1E051, 80 → 7F |
| [verify_combat](../tools/verify_combat.py) | [OriginalCombatChecks](../tests/OriginalCombatChecks.cs) | Unicorn BFFD, 01 → 02 |
| [verify_command_panel](../tools/verify_command_panel.py) | [HudChecks](../tests/HudChecks.cs) | Unicorn 6EDA, 06 → 05 |
| [verify_complete_save](../tools/verify_complete_save.py) | [CompleteSaveChecks](../tests/CompleteSaveChecks.cs) | C# seed XOR 1 |
| [verify_construction](../tools/verify_construction.py) | [OriginalConstructionChecks](../tests/OriginalConstructionChecks.cs) | Unicorn B09A, 18 → 1C |
| [verify_contact_queue](../tools/verify_contact_queue.py) | [ContactQueueChecks](../tests/ContactQueueChecks.cs) | Unicorn: 4 поломки очереди контактов/истечения, 384 последовательности; [test_contact_queue](../tests/test_contact_queue.py) |
| [verify_container](../tools/verify_container.py) | [OriginalContainerChecks](../tests/OriginalContainerChecks.cs) | C# timer XOR 1 |
| [verify_corpse](../tools/verify_corpse.py) | [OriginalCorpseChecks](../tests/OriginalCorpseChecks.cs) | Unicorn 9858, 07 → 00 |
| [verify_credits](../tools/verify_credits.py) | [OriginalCreditsChecks](../tests/OriginalCreditsChecks.cs) | Unicorn 19481, 80 → 7F |
| [verify_credits_play](../tools/verify_credits_play.py) | [CreditsScreenChecks](../tests/CreditsScreenChecks.cs) | Unicorn: 3 валидные поломки (шаг кнопки 1C67F, задержка стрелки 1C7E9, шаг ролика 1CAA7); 60 случайных прогонов экрана «От авторов»; [test_credits_play](../tests/test_credits_play.py) |
| [verify_cursor_animation](../tools/verify_cursor_animation.py) | [CursorChecks](../tests/CursorChecks.cs) | Unicorn 3DCA, 04 → 03 |
| [verify_dat_wrk](../tools/verify_dat_wrk.py) | [OriginalDatWrkChecks](../tests/OriginalDatWrkChecks.cs) | Unicorn 359B, 04 → 05 |
| [verify_death](../tools/verify_death.py) | [OriginalDeathChecks](../tests/OriginalDeathChecks.cs) | Unicorn 95E5, F4 → F5 |
| [verify_defeat_input](../tools/verify_defeat_input.py) | [OriginalDefeatInputChecks](../tests/OriginalDefeatInputChecks.cs) | Unicorn 11571, 10 → 11 |
| [verify_demo_playback](../tools/verify_demo_playback.py) | [OriginalDemoPlaybackChecks](../tests/OriginalDemoPlaybackChecks.cs) | Unicorn 11623, 06 → 05 |
| [verify_demo_recording](../tools/verify_demo_recording.py) | [DemoRecordingChecks](../tests/DemoRecordingChecks.cs) | Unicorn 11512, 03 → 02 |
| [verify_diplomacy](../tools/verify_diplomacy.py) | [OriginalDiplomacyChecks](../tests/OriginalDiplomacyChecks.cs) | C# time XOR 1 |
| [verify_diplomacy_windows](../tools/verify_diplomacy_windows.py) | [OriginalDiplomacyWindowChecks](../tests/OriginalDiplomacyWindowChecks.cs) | Unicorn E7B0, 01 → 00 |
| [verify_effect_pool](../tools/verify_effect_pool.py) | [OriginalEffectPoolChecks](../tests/OriginalEffectPoolChecks.cs) | C# cx XOR 1 |
| [verify_effect_sparks](../tools/verify_effect_sparks.py) | [EffectSparkChecks](../tests/EffectSparkChecks.cs) | Unicorn ARMY__00.WRK+70A 08 → 04, Unicorn ARMY__00.WRK+73E 7D → 7E |
| [verify_enemy_search](../tools/verify_enemy_search.py) | [OriginalTargetChecks](../tests/OriginalTargetChecks.cs) | C# hostile XOR 2 |
| [verify_entry_fragments](../tools/verify_entry_fragments.py) | [OriginalEntryFragmentsChecks](../tests/OriginalEntryFragmentsChecks.cs) | Unicorn 2480, FC → FD |
| [verify_entry_padding](../tools/verify_entry_padding.py) | — | LE:1 XOR 1 в каждом байте заполнения и по краям пяти диапазонов |
| [verify_episode_files](../tools/verify_episode_files.py) | [CampaignEpisodeFilesChecks](../tests/CampaignEpisodeFilesChecks.cs) | Unicorn 3324, 00 → 01 |
| [verify_extended_flags](../tools/verify_extended_flags.py) | [ExtendedFlagsChecks](../tests/ExtendedFlagsChecks.cs) | Unicorn ADC AL,BL → ADD AL,BL, меняется только хеш ADC |
| [verify_fauna](../tools/verify_fauna.py) | [OriginalFaunaChecks](../tests/OriginalFaunaChecks.cs) | C# health XOR 1 |
| [verify_fire](../tools/verify_fire.py) | [OriginalFireChecks](../tests/OriginalFireChecks.cs) | Unicorn D70B, 08 → 09 |
| [verify_fog_minimap](../tools/verify_fog_minimap.py) | [FogReadersChecks](../tests/FogReadersChecks.cs) | Unicorn A21C, 80 → 81 |
| [verify_fog_pass](../tools/verify_fog_pass.py) | [FogPassChecks](../tests/FogPassChecks.cs) | Unicorn 9F5A, маска чётности 1 → 0 |
| [verify_fog_raster](../tools/verify_fog_raster.py) | [OriginalFogChecks](../tests/OriginalFogChecks.cs) | Unicorn 9F5A, 01 → 00 |
| [verify_fog_readers](../tools/verify_fog_readers.py) | [FogReadersChecks](../tests/FogReadersChecks.cs) | Unicorn 5B0F, 05 → 06 |
| [verify_footstep_frames](../tools/verify_footstep_frames.py) | [FootstepFrameChecks](../tests/FootstepFrameChecks.cs) | Unicorn 727C, 0F → 0E |
| [verify_forestry](../tools/verify_forestry.py) | [OriginalForestryChecks](../tests/OriginalForestryChecks.cs) | Unicorn D127, 07 → 06 |
| [verify_format_dispatch](../tools/verify_format_dispatch.py) | [OriginalFormatDispatchChecks](../tests/OriginalFormatDispatchChecks.cs) | Unicorn D46, 69 → 68 |
| [verify_frame_range](../tools/verify_frame_range.py) | [OriginalFrameRangeChecks](../tests/OriginalFrameRangeChecks.cs) | C# base XOR 1 |
| [verify_gate_motion](../tools/verify_gate_motion.py) | [OriginalGateMotionChecks](../tests/OriginalGateMotionChecks.cs) | C# f17 XOR 1 |
| [verify_goods_dispatch](../tools/verify_goods_dispatch.py) | [GoodsDispatchChecks](../tests/GoodsDispatchChecks.cs) | Unicorn 11EB2, 02 → 03 |
| [verify_ground_items](../tools/verify_ground_items.py) | [GroundItemChecks](../tests/GroundItemChecks.cs), [GroundItemSkirmishChecks](../tests/GroundItemSkirmishChecks.cs), [LeaderGroundChecks](../tests/LeaderGroundChecks.cs) | Unicorn 125C8, 14 → 13 |
| [verify_group_panel](../tools/verify_group_panel.py) | [OriginalGroupPanelChecks](../tests/OriginalGroupPanelChecks.cs), [OriginalUnitActionChecks](../tests/OriginalUnitActionChecks.cs), [PaletteClockChecks](../tests/PaletteClockChecks.cs) | Копия C# в отдельном каталоге, изменение первого байта каждого из двух шаблонов |
| [verify_hermit](../tools/verify_hermit.py) | [OriginalRufinChecks](../tests/OriginalRufinChecks.cs) | Unicorn ARMY__03.WRK+DE0 7F → 7E (onis) |
| [verify_hermit_things](../tools/verify_hermit_things.py) | [HermitThingsChecks](../tests/HermitThingsChecks.cs) | Unicorn: 2 валидные поломки (загрузка копирует одну вещь вместо 20, поиск 11BE0 ничего не находит); 14 сцен по 300 шагов; [test_hermit_things](../tests/test_hermit_things.py) |
| [verify_hermit_turn](../tools/verify_hermit_turn.py) | [HermitTurnChecks](../tests/HermitTurnChecks.cs) | Unicorn: 3 валидные поломки 209B0 (приказ отшельника, частота и отбор зверей), 640 ходов карты 4, у каждой свои ходы; [test_hermit_turn](../tests/test_hermit_turn.py) |
| [verify_horde_ore_cycle](../tools/verify_horde_ore_cycle.py) | [HordeOreCycleChecks](../tests/HordeOreCycleChecks.cs) | Unicorn: 6 поломок рудного цикла C1C/86B6, 12×240 тактов; [test_horde_ore_cycle](../tests/test_horde_ore_cycle.py) |
| [verify_horde_ore_depletion](../tools/verify_horde_ore_depletion.py) | [HordeOreDepletionChecks](../tests/HordeOreDepletionChecks.cs) | Unicorn: 6 поломок 8F70/истощения, 6×300 тактов; [test_horde_ore_depletion](../tests/test_horde_ore_depletion.py) |
| [verify_input_interrupts](../tools/verify_input_interrupts.py) | [OriginalInputInterruptsChecks](../tests/OriginalInputInterruptsChecks.cs) | Unicorn 4109, E0 → E1 |
| [verify_inventory_window](../tools/verify_inventory_window.py) | [InventoryWindowChecks](../tests/InventoryWindowChecks.cs) | Unicorn 125E2, 14 → 13 |
| [verify_item_use](../tools/verify_item_use.py) | [OriginalItemUseChecks](../tests/OriginalItemUseChecks.cs) | C# create_zf XOR 1 |
| [verify_items](../tools/verify_items.py) | [OriginalItemChecks](../tests/OriginalItemChecks.cs) | Unicorn 11F28, 18 → 19, C# gold XOR 1 |
| [verify_key_translation](../tools/verify_key_translation.py) | [KeyTranslationChecks](../tests/KeyTranslationChecks.cs) | три замены операндов |
| [verify_lab](../tools/verify_lab.py) | [OriginalLabResearchChecks](../tests/OriginalLabResearchChecks.cs) | C# remaining XOR 1 |
| [verify_lab_screen](../tools/verify_lab_screen.py) | [OriginalLabScreenChecks](../tests/OriginalLabScreenChecks.cs) | Unicorn BF58, 01 → 02 |
| [verify_lab_world](../tools/verify_lab_world.py) | — | C# campaign-hour: XOR 1 поля оставшейся оплаты лаборатории, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py) |
| [verify_le_data](../tools/verify_le_data.py) | — | LE:1 XOR 1 в каждом байте девяти диапазонов данных |
| [verify_leader_buildcheck](../tools/verify_leader_buildcheck.py) | [BuildCheckOracleChecks](../tests/BuildCheckOracleChecks.cs) | Unicorn: 10 поломок AF07 и DAT замка; [test_leader_buildcheck](../tests/test_leader_buildcheck.py) |
| [verify_load_dialog](../tools/verify_load_dialog.py) | [OriginalLoadDialogChecks](../tests/OriginalLoadDialogChecks.cs) | Unicorn 12E6D, 60 → 61 |
| [verify_lumbermill](../tools/verify_lumbermill.py) | [OriginalLumbermillChecks](../tests/OriginalLumbermillChecks.cs) | Unicorn ARMY__02.WRK+40A, 0A → 0B |
| [verify_mage_cloak](../tools/verify_mage_cloak.py) | [OriginalMageCloakChecks](../tests/OriginalMageCloakChecks.cs) | C# charge XOR 1 |
| [verify_mage_dispatch](../tools/verify_mage_dispatch.py) | [MageDispatchChecks](../tests/MageDispatchChecks.cs) | Unicorn 8248, 40 → 41 |
| [verify_mage_spell](../tools/verify_mage_spell.py) | [OriginalMageSpellChecks](../tests/OriginalMageSpellChecks.cs) | C# seed XOR 1 |
| [verify_manuscript_window](../tools/verify_manuscript_window.py) | [ManuscriptWindowChecks](../tests/ManuscriptWindowChecks.cs) | Unicorn 11F06, 03 → 04 |
| [verify_map_events](../tools/verify_map_events.py) | [MapEventOracleChecks](../tests/MapEventOracleChecks.cs) | Unicorn: 6 поломок трёх сценарных объектов, 48 случаев / 1536 снимков; [test_map_events_oracle](../tests/test_map_events_oracle.py) |
| [verify_menu_animation](../tools/verify_menu_animation.py) | [OriginalMenuAnimationChecks](../tests/OriginalMenuAnimationChecks.cs) | Unicorn 18EDE, 13 → 12 |
| [verify_menu_button_hover](../tools/verify_menu_button_hover.py) | [OriginalMenuPlaqueHoverChecks](../tests/OriginalMenuPlaqueHoverChecks.cs) | Unicorn 18EE8, 28 → 24 |
| [verify_menu_button_press](../tools/verify_menu_button_press.py) | [OriginalMenuPlaqueChecks](../tests/OriginalMenuPlaqueChecks.cs) | Unicorn 18EDE, 13 → 12 |
| [verify_menu_cursor](../tools/verify_menu_cursor.py) | — | Unicorn 18CEB, 40 → 41 |
| [verify_menu_cycle](../tools/verify_menu_cycle.py) | — | Unicorn 18C94, фаза 0 → 2 |
| [verify_menu_hourglass](../tools/verify_menu_hourglass.py) | [OriginalMenuHourglassChecks](../tests/OriginalMenuHourglassChecks.cs) | Unicorn 18EE8, 28 → 24 |
| [verify_menu_orb](../tools/verify_menu_orb.py) | — | Unicorn 1944D, 03 → 02 |
| [verify_menu_widgets](../tools/verify_menu_widgets.py) | [OriginalMenuWidgetChecks](../tests/OriginalMenuWidgetChecks.cs) | Unicorn 18EE8, 28 → 24 |
| [verify_message_loop](../tools/verify_message_loop.py) | [OriginalMessageLoopChecks](../tests/OriginalMessageLoopChecks.cs) | Unicorn 1C419, 00 → 01 |
| [verify_mine_deposits](../tools/verify_mine_deposits.py) | [MineChecks](../tests/MineChecks.cs) | Unicorn B3FA, 05 → 06 |
| [verify_missing_pool_effects](../tools/verify_missing_pool_effects.py) | — | Unicorn: испорченный WRK и отключённое порождение потомка; [test_missing_pool_effects_oracles](../tests/test_missing_pool_effects_oracles.py) |
| [verify_motion_preparation](../tools/verify_motion_preparation.py) | [OriginalMotionPreparationChecks](../tests/OriginalMotionPreparationChecks.cs) | Unicorn 9B13, 20 → 1F |
| [verify_movement_admission](../tools/verify_movement_admission.py) | [OriginalMovementAdmissionChecks](../tests/OriginalMovementAdmissionChecks.cs) | Unicorn 7D02, C7 → C8 |
| [verify_music](../tools/verify_music.py) | [MusicChecks](../tests/MusicChecks.cs) | Unicorn 1CC0C, 01 → 02 |
| [verify_mutiny](../tools/verify_mutiny.py) | [MutinyChecks](../tests/MutinyChecks.cs) | Unicorn: 3 валидные поломки 117C5/116BA (половина запасов, цена бойца, сила нового поселения); 20 мятежей на картах 1–10; [test_mutiny](../tests/test_mutiny.py) |
| [verify_name_lookup](../tools/verify_name_lookup.py) | [OriginalNameLookupChecks](../tests/OriginalNameLookupChecks.cs) | C# eax XOR 1 |
| [verify_neighbors](../tools/verify_neighbors.py) | [OriginalLineNeighborChecks](../tests/OriginalLineNeighborChecks.cs) | Unicorn BC46, 05 → 06 |
| [verify_new_unit_facing](../tools/verify_new_unit_facing.py) | [NewUnitFacingChecks](../tests/NewUnitFacingChecks.cs) | Unicorn: 5 поломок A758, A97D, 894B и AE3A; [test_new_unit_facing](../tests/test_new_unit_facing.py) |
| [verify_object_alloc](../tools/verify_object_alloc.py) | [OriginalObjectAllocChecks](../tests/OriginalObjectAllocChecks.cs) | C# owner XOR 1 |
| [verify_object_cycle](../tools/verify_object_cycle.py) | [ObjectCycleChecks](../tests/ObjectCycleChecks.cs) | Unicorn 42DA, 02 → 03 |
| [verify_object_scripts](../tools/verify_object_scripts.py) | [OriginalObjectScriptChecks](../tests/OriginalObjectScriptChecks.cs) | Unicorn ARMY__03.WRK+196 BF → BE (obj-rockfall) по сохранённым входам, генератор теперь использует tflags |
| [verify_object_transfer](../tools/verify_object_transfer.py) | [OriginalObjectTransferChecks](../tests/OriginalObjectTransferChecks.cs) | C# seed XOR 1 |
| [verify_occupancy](../tools/verify_occupancy.py) | [OriginalOccupancyChecks](../tests/OriginalOccupancyChecks.cs) | Unicorn 43D9, 04 → 00 |
| [verify_occupancy_claim](../tools/verify_occupancy_claim.py) | [OccupancyClaimChecks](../tests/OccupancyClaimChecks.cs) | Unicorn 4439, 03 → 02 |
| [verify_order_capture](../tools/verify_order_capture.py) | [OrderCaptureChecks](../tests/OrderCaptureChecks.cs) | Unicorn: 8 поломок 1FB9C/20232 и одиночного приказа; [test_order_capture](../tests/test_order_capture.py) |
| [verify_order_dispatch](../tools/verify_order_dispatch.py) | [OriginalOrderDispatchChecks](../tests/OriginalOrderDispatchChecks.cs) | Unicorn 61C6, 01 → 02 |
| [verify_ore_extraction](../tools/verify_ore_extraction.py) | [OriginalOreChecks](../tests/OriginalOreChecks.cs) | Unicorn CCAD, BF → FF |
| [verify_palette_cycles](../tools/verify_palette_cycles.py) | [OriginalPaletteCyclesChecks](../tests/OriginalPaletteCyclesChecks.cs) | Unicorn 1951E, 3F → 3E |
| [verify_participant_capacity](../tools/verify_participant_capacity.py) | — | Unicorn 2E4C, FAE8, FDBE (участники, сохранение, загрузка) |
| [verify_participant_stats](../tools/verify_participant_stats.py) | [OriginalParticipantStatsChecks](../tests/OriginalParticipantStatsChecks.cs) | C# tick XOR 1 |
| [verify_phantom](../tools/verify_phantom.py) | [OriginalPhantomChecks](../tests/OriginalPhantomChecks.cs) | C# seed XOR 1 |
| [verify_phantom_appearance](../tools/verify_phantom_appearance.py) | [PhantomAppearanceChecks](../tests/PhantomAppearanceChecks.cs) | Unicorn: 6 поломок AE3A на двух настоящих шаблонах; [test_phantom_appearance](../tests/test_phantom_appearance.py) |
| [verify_pit](../tools/verify_pit.py) | [OriginalPitChecks](../tests/OriginalPitChecks.cs) | C# frame XOR 1 |
| [verify_pit_place](../tools/verify_pit_place.py) | [WorkerPitChecks](../tests/WorkerPitChecks.cs) | Unicorn: 4 поломки DE0C (третья плоскость, оба сравнения свойства, шаг строки), 600 мест; [test_worker_pit](../tests/test_worker_pit.py) |
| [verify_pixel_shuffles](../tools/verify_pixel_shuffles.py) | [PixelShuffleChecks](../tests/PixelShuffleChecks.cs) | Unicorn 16A91, DL → DH, меняется только 16A8E |
| [verify_placement](../tools/verify_placement.py) | [OriginalPlacementChecks](../tests/OriginalPlacementChecks.cs) | C# seed XOR 1 |
| [verify_placement_entries](../tools/verify_placement_entries.py) | [OriginalPlacementEntriesChecks](../tests/OriginalPlacementEntriesChecks.cs) | Unicorn 6A3A, 06 → 07 |
| [verify_player_away_ai](../tools/verify_player_away_ai.py) | [PlayerAwayAiChecks](../tests/PlayerAwayAiChecks.cs) | Unicorn: 3 валидные поломки назначения характера; 6 реальных состояний и 800h шагов на карте; [test_player_away_ai](../tests/test_player_away_ai.py) |
| [verify_player_maps](../tools/verify_player_maps.py) | [CampaignRandomChecks](../tests/CampaignRandomChecks.cs), [PlayerMapsChecks](../tests/PlayerMapsChecks.cs) | Unicorn: 2 валидные поломки (ссылка на павшую цель остаётся 436E, здоровье 912E не убывает); карты 1–10 с войском игрока, до 9000 обновлений; [test_player_maps](../tests/test_player_maps.py) |
| [verify_player_research](../tools/verify_player_research.py) | [PlayerResearchChecks](../tests/PlayerResearchChecks.cs) | C# player-research: XOR 1 ожидаемой цены первого исследования, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py) |
| [verify_player_screen](../tools/verify_player_screen.py) | [PlayerScreenDataChecks](../tests/PlayerScreenDataChecks.cs) | Unicorn 1B594, 01 → 00 |
| [verify_pool_allocator](../tools/verify_pool_allocator.py) | [PoolAllocatorChecks](../tests/PoolAllocatorChecks.cs) | Unicorn A83C, 80 → 40 |
| [verify_population](../tools/verify_population.py) | [PopulationChecks](../tests/PopulationChecks.cs) | Unicorn D42D, 05 → 06 |
| [verify_population_pool](../tools/verify_population_pool.py) | [PopulationPoolChecks](../tests/PopulationPoolChecks.cs) | Unicorn D42D, 05 → 04 |
| [verify_probe](../tools/verify_probe.py) | [OriginalMovementAdmissionChecks](../tests/OriginalMovementAdmissionChecks.cs) | Unicorn 7A7A, 03 → 02 |
| [verify_production](../tools/verify_production.py) | [ProductionChecks](../tests/ProductionChecks.cs) | Unicorn A94B, 00 → 01 |
| [verify_production_step](../tools/verify_production_step.py) | [OriginalProductionStepChecks](../tests/OriginalProductionStepChecks.cs) | Unicorn A94B, 00 → 01 |
| [verify_quest](../tools/verify_quest.py) | [OriginalQuestChecks](../tests/OriginalQuestChecks.cs) | C# parameter XOR 1 |
| [verify_resources](../tools/verify_resources.py) | [ResourceChecks](../tests/ResourceChecks.cs) | Unicorn 2F05, 15 → 19 |
| [verify_route_contact](../tools/verify_route_contact.py) | [RouteContactChecks](../tests/RouteContactChecks.cs) | Unicorn 811E, 20 → 21 |
| [verify_route_plan](../tools/verify_route_plan.py) | [OriginalRouteSearchChecks](../tests/OriginalRouteSearchChecks.cs) | Unicorn 73CB, FF → FE (64 цели на свободной карте) |
| [verify_route_pool](../tools/verify_route_pool.py) | [OriginalRoutePoolChecks](../tests/OriginalRoutePoolChecks.cs) | Unicorn 7FC3, 0F → 0E |
| [verify_route_preparation](../tools/verify_route_preparation.py) | [RoutePreparationChecks](../tests/RoutePreparationChecks.cs) | три замены операндов |
| [verify_route_reachability](../tools/verify_route_reachability.py) | — | LE:1 7971, смещение перехода обнулено |
| [verify_route_search](../tools/verify_route_search.py) | [OriginalRouteSearchChecks](../tests/OriginalRouteSearchChecks.cs) | Unicorn 7459, 05 → 06 (64 цели на свободной карте) |
| [verify_rufin](../tools/verify_rufin.py) | [OriginalRufinChecks](../tests/OriginalRufinChecks.cs) | Unicorn ARMY__03.WRK+90D 7F → 7E (rufin) |
| [verify_runtime_entries](../tools/verify_runtime_entries.py) | [OriginalRuntimeEntriesChecks](../tests/OriginalRuntimeEntriesChecks.cs) | Unicorn AE6, 68 → 69 |
| [verify_save_container](../tools/verify_save_container.py) | [OriginalSaveContainerChecks](../tests/OriginalSaveContainerChecks.cs) | C# fill XOR 1 |
| [verify_scenario_tail](../tools/verify_scenario_tail.py) | — | Unicorn 2E36, чтение 1025 вместо 1024 |
| [verify_screen_exit](../tools/verify_screen_exit.py) | [OriginalScreenExitChecks](../tests/OriginalScreenExitChecks.cs) | Unicorn 32F9, AL=1 при вызове 11460 |
| [verify_screen_players](../tools/verify_screen_players.py) | [OriginalScreenPlayersChecks](../tests/OriginalScreenPlayersChecks.cs) | Unicorn 1B604, 01 → 00 |
| [verify_scroll](../tools/verify_scroll.py) | [ScrollChecks](../tests/ScrollChecks.cs) | C# pan XOR 1 |
| [verify_siege](../tools/verify_siege.py) | [SiegeStormChecks](../tests/SiegeStormChecks.cs) | Unicorn: 2 валидные поломки (порог бегства 916C, запись CD6A за лабораторией убрана); 12 сцен до 3000 шагов карт 2, 7 и 9; [test_siege](../tests/test_siege.py) |
| [verify_slot_snapshot](../tools/verify_slot_snapshot.py) | [SlotSnapshotChecks](../tests/SlotSnapshotChecks.cs) | C# seed XOR 1 |
| [verify_smacker_blocks](../tools/verify_smacker_blocks.py) | [OriginalSmackerBlocksChecks](../tests/OriginalSmackerBlocksChecks.cs) | Unicorn 176ED, C5 → C1 |
| [verify_snapshot_route](../tools/verify_snapshot_route.py) | — | Unicorn 7459, сдвиг 5 → 6, синтетический снимок 8×8 |
| [verify_sound](../tools/verify_sound.py) | [SoundChecks](../tests/SoundChecks.cs) | Unicorn 14191, 08 → 09 |
| [verify_sound_environment](../tools/verify_sound_environment.py) | [OriginalSoundEnvironmentChecks](../tests/OriginalSoundEnvironmentChecks.cs) | Unicorn 13CFD, 3D → 3C |
| [verify_spatial](../tools/verify_spatial.py) | [OriginalSpatialChecks](../tests/OriginalSpatialChecks.cs) | Unicorn 7206, 02 → 03 |
| [verify_spot](../tools/verify_spot.py) | [OriginalSpotChecks](../tests/OriginalSpotChecks.cs) | C# seed XOR 1 |
| [verify_start_phantom](../tools/verify_start_phantom.py) | [StartPhantomChecks](../tests/StartPhantomChecks.cs) | Unicorn: 3 валидные поломки появления/жизни/частоты; 6×300 обновлений карты 1, реальные службы; [test_start_phantom](../tests/test_start_phantom.py) |
| [verify_state_reader](../tools/verify_state_reader.py) | [OriginalStateReaderChecks](../tests/OriginalStateReaderChecks.cs) | C# seed XOR 1 |
| [verify_state_writer](../tools/verify_state_writer.py) | [OriginalStateWriterChecks](../tests/OriginalStateWriterChecks.cs) | C# seed XOR 1 |
| [verify_status_bars](../tools/verify_status_bars.py) | [StatusBarChecks](../tests/StatusBarChecks.cs) | Unicorn 63EC, 22 → 23 |
| [verify_stereo_mixer](../tools/verify_stereo_mixer.py) | [OriginalStereoMixerChecks](../tests/OriginalStereoMixerChecks.cs) | Unicorn 13F57, 80 → 81 |
| [verify_talk_world](../tools/verify_talk_world.py) | — | C# campaign-hour: XOR 1 отношения к соседу после знакомства, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py) |
| [verify_tech](../tools/verify_tech.py) | [OriginalTechChecks](../tests/OriginalTechChecks.cs) | Unicorn A6D0, 80 → 40 |
| [verify_template_pointer](../tools/verify_template_pointer.py) | [TemplatePointerChecks](../tests/TemplatePointerChecks.cs) | Unicorn: 3 поломки шага DAT и полей DL/DH, 96 загрузок / 11712 приказов; [test_template_pointer](../tests/test_template_pointer.py) |
| [verify_texts](../tools/verify_texts.py) | [TextsChecks](../tests/TextsChecks.cs) | Unicorn 692A, 1F → 1E |
| [verify_tower](../tools/verify_tower.py) | [OriginalTowerChecks](../tests/OriginalTowerChecks.cs) | C# condition XOR 1 |
| [verify_tower_tail](../tools/verify_tower_tail.py) | [TowerTailChecks](../tests/TowerTailChecks.cs) | Unicorn ARMY__01.WRK+781 40 → 20, Unicorn ARMY__02.WRK+D66 40 → 20 |
| [verify_transition_screens](../tools/verify_transition_screens.py) | — | Unicorn 1C4CB, палитра экрана 13 на экране 9 |
| [verify_turn_order](../tools/verify_turn_order.py) | [TurnOrderChecks](../tests/TurnOrderChecks.cs) | Unicorn: 2 валидные поломки (условие 1E877, регистр CH в 1EB11); 10 карт × 2112 шагов D3E5/1E7EA; [test_turn_order](../tests/test_turn_order.py) |
| [verify_unit_actions](../tools/verify_unit_actions.py) | [OriginalUnitActionChecks](../tests/OriginalUnitActionChecks.cs), [PaletteClockChecks](../tests/PaletteClockChecks.cs) | Unicorn 8E3F, маска 0F → 00 (единственный вход f8e3c) |
| [verify_unit_motion](../tools/verify_unit_motion.py) | [OriginalUnitMotionChecks](../tests/OriginalUnitMotionChecks.cs) | Unicorn 9227, 40 → 41 |
| [verify_unit_move](../tools/verify_unit_move.py) | [OriginalUnitMoveChecks](../tests/OriginalUnitMoveChecks.cs) | Unicorn 1295B, FF → FE |
| [verify_unit_orders](../tools/verify_unit_orders.py) | [OriginalUnitOrdersChecks](../tests/OriginalUnitOrdersChecks.cs) | Unicorn 8CAA, 0F → 0E |
| [verify_unit_scripts](../tools/verify_unit_scripts.py) | [OriginalUnitScriptChecks](../tests/OriginalUnitScriptChecks.cs) | C# seed XOR 1 |
| [verify_unit_walk](../tools/verify_unit_walk.py) | [OriginalUnitWalkChecks](../tests/OriginalUnitWalkChecks.cs) | Unicorn 70F2, FF → FE |
| [verify_update_tail](../tools/verify_update_tail.py) | [OriginalAttackChecks](../tests/OriginalAttackChecks.cs) | Unicorn 434F, 19 → 1A |
| [verify_victory_services](../tools/verify_victory_services.py) | [OriginalVictoryServicesChecks](../tests/OriginalVictoryServicesChecks.cs) | Unicorn 18E0B, 40 → 41 |
| [verify_victory_text](../tools/verify_victory_text.py) | [OriginalVictoryTextChecks](../tests/OriginalVictoryTextChecks.cs) | Unicorn 1CCE8, 8F → 90 |
| [verify_visibility](../tools/verify_visibility.py) | [OriginalVisibilityChecks](../tests/OriginalVisibilityChecks.cs) | C# seed XOR 1 |
| [verify_visit](../tools/verify_visit.py) | [OriginalVisitChecks](../tests/OriginalVisitChecks.cs) | Unicorn 9036, 08 → 07 |
| [verify_voice_phase](../tools/verify_voice_phase.py) | [StartPhantomChecks](../tests/StartPhantomChecks.cs) | Unicorn: 3 валидные поломки A444 (расстояние, часы, проверка BL), 300 обновлений карты 1; [test_voice_phase](../tests/test_voice_phase.py) |
| [verify_volcano](../tools/verify_volcano.py) | [OriginalVolcanoChecks](../tests/OriginalVolcanoChecks.cs) | C# x XOR 1 |
| [verify_volcano_script](../tools/verify_volcano_script.py) | [VolcanoScriptChecks](../tests/VolcanoScriptChecks.cs) | Unicorn ARMY__04.WRK+A9 01 → 02, Unicorn ARMY__04.WRK+DC 24 → 25, Unicorn ARMY__04.WRK+116 01 → 02 |
| [verify_waiting_visitor](../tools/verify_waiting_visitor.py) | [WaitingVisitorChecks](../tests/WaitingVisitorChecks.cs) | Unicorn C5BC, 03 → 02 |
| [verify_wind](../tools/verify_wind.py) | [OriginalWindChecks](../tests/OriginalWindChecks.cs) | Unicorn 9E7E, E8 → E7 |
| [verify_work_358](../tools/verify_work_358.py) | — | Unicorn 11221, смещение кадра 2 → 4 при событии 3 (только виджеты) |
| [verify_work_sprites](../tools/verify_work_sprites.py) | [WorkSpriteChecks](../tests/WorkSpriteChecks.cs) | Unicorn 1DF20, 80 → 7F |
| [verify_worker_animation](../tools/verify_worker_animation.py) | [OriginalWorkerAnimationChecks](../tests/OriginalWorkerAnimationChecks.cs) | Unicorn 9466, 07 → 06 |
| [verify_worker_approach](../tools/verify_worker_approach.py) | [OriginalWorkerApproachChecks](../tests/OriginalWorkerApproachChecks.cs) | Unicorn 9665, 04 → 03 |
| [verify_worker_cycle](../tools/verify_worker_cycle.py) | [WorkerCycleChecks](../tests/WorkerCycleChecks.cs) | Unicorn 85D8, 05 → 04 |
| [verify_worker_delivery](../tools/verify_worker_delivery.py) | [OriginalWorkerDeliveryChecks](../tests/OriginalWorkerDeliveryChecks.cs) | Unicorn 900A, F3 → E3 |
| [verify_worker_motion](../tools/verify_worker_motion.py) | [WorkerMotionChecks](../tests/WorkerMotionChecks.cs) | Unicorn 93C2, 05 → 04 |
| [verify_worker_receivers](../tools/verify_worker_receivers.py) | [WorkerCycleChecks](../tests/WorkerCycleChecks.cs) | Unicorn 8FA3, 91 → 90 |
| [verify_worker_squad_world](../tools/verify_worker_squad_world.py) | [WorkerSquadWorldChecks](../tests/WorkerSquadWorldChecks.cs) | Unicorn: 3 валидные поломки рубки/раздачи шахты; 8×300 шагов мира, настоящие WRK и приёмники; [test_worker_squad_world](../tests/test_worker_squad_world.py) |
| [verify_world_sounds](../tools/verify_world_sounds.py) | [WorldSoundsChecks](../tests/WorldSoundsChecks.cs) | Unicorn: 3 валидные поломки (клетка звука эффекта A48F и объекта A42A со сдвигом 4, время отхода 1F733 на каждом шаге); карты 1–10 по 15000 обновлений; [test_world_sounds](../tests/test_world_sounds.py) |
| [verify_wrk_dispatch_tails](../tools/verify_wrk_dispatch_tails.py) | [WrkDispatchTailChecks](../tests/WrkDispatchTailChecks.cs) | Unicorn: FS→DS и E9→F1 в десяти WRK-хвостах, 1280 входов; [test_wrk_dispatch_tails](../tests/test_wrk_dispatch_tails.py) |
| [verify_wrk_tail_calls](../tools/verify_wrk_tail_calls.py) | [WrkTailCallChecks](../tests/WrkTailCallChecks.cs) | Unicorn: FS→DS и E9→F1 в трёх WRK-хвостах, 384 входа; [test_wrk_tail_calls](../tests/test_wrk_tail_calls.py) |
| [verify_wrk_worker](../tools/verify_wrk_worker.py) | [WrkWorkerChecks](../tests/WrkWorkerChecks.cs) | Unicorn ARMY__02.WRK+764 80 → 40, Unicorn ARMY__02.WRK+98A 01 → 02, Unicorn ARMY__02.WRK+A79 01 → 02 |
