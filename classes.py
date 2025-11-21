# -*- coding: utf-8 -*-
"""
This module defines the data classes that mirror the structure of the database tables.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, ForeignKey, DateTime, Boolean, Float, Table
)
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session
import random

Base = declarative_base()

# Association table for GameConfiguration and Rule (many-to-many)
game_configuration_have_rule = Table('GAME_CONFIGURATION_HAVE_RULE', Base.metadata,
    Column('id_game_configuration', Integer, ForeignKey('GAME_CONFIGURATION.id'), primary_key=True),
    Column('id_rule', Integer, ForeignKey('RULE.id'), primary_key=True)
)

# Association table for GameConfiguration and SpecificConstraint (many-to-many)
game_configuration_have_specific_constraint = Table('GAME_CONFIGURATION_HAVE_SPECIFIC_CONSTRAINT', Base.metadata,
    Column('id_game_configuration', Integer, ForeignKey('GAME_CONFIGURATION.id'), primary_key=True),
    Column('id_specific_constraint', Integer, ForeignKey('SPECIFIC_CONSTRAINT.id'), primary_key=True)
)

class World(Base):
    """
    Represents the WORLD table.
    """
    __tablename__ = 'WORLD'
    id = Column(Integer, primary_key=True)
    period = Column(String(100), nullable=False)
    context = Column(Text, nullable=False)

    game_configurations = relationship("GameConfiguration", back_populates="world")


class Rule(Base):
    """
    Represents the RULE table.
    """
    __tablename__ = 'RULE'
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    prompt = Column(Text, nullable=False)
    consequences = Column(Text, nullable=False)

class SpecificConstraint(Base):
    """
    Represents the SPECIFIC_CONSTRAINT table.
    """
    __tablename__ = 'SPECIFIC_CONSTRAINT'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    detail = Column(Text, nullable=False)


class GameConfiguration(Base):
    """
    Represents the GAME_CONFIGURATION table and its relationships.
    """
    __tablename__ = 'GAME_CONFIGURATION'
    id = Column(Integer, primary_key=True)
    id_world = Column(Integer, ForeignKey('WORLD.id'), nullable=False)
    player_count = Column(Integer, nullable=False)
    n_rules = Column(Integer)
    n_end_condition = Column(Integer)
    n_criterion = Column(Integer)

    # Relationships
    world = relationship("World", back_populates="game_configurations")
    
    rules = relationship("Rule",
                         secondary=game_configuration_have_rule,
                         backref="game_configurations")
                         
    specific_constraints = relationship("SpecificConstraint",
                                        secondary=game_configuration_have_specific_constraint,
                                        backref="game_configurations")

    end_condition_associations = relationship("GameConfigurationHaveEndCondition", back_populates="game_configuration")
    success_criterion_associations = relationship("GameConfigurationHaveCriterion", back_populates="game_configuration")
    prompt_histories = relationship("PromptHistory", back_populates="game_configuration")


class EndCondition(Base):
    """
    Represents the END_CONDITION table.
    """
    __tablename__ = 'END_CONDITION'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    detail = Column(Text, nullable=False)


class SuccessCriterion(Base):
    """
    Represents the SUCCESS_CRITERION table.
    """
    __tablename__ = 'SUCCESS_CRITERION'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    detail = Column(Text, nullable=False)


class GameConfigurationHaveEndCondition(Base):
    """
    Represents the GAME_CONFIGURATION_HAVE_END_CONDITION join table.
    """
    __tablename__ = 'GAME_CONFIGURATION_HAVE_END_CONDITION'
    id_game_configuration = Column(Integer, ForeignKey('GAME_CONFIGURATION.id'), primary_key=True)
    id_end_condition = Column(Integer, ForeignKey('END_CONDITION.id'), primary_key=True)
    is_revealed = Column(Boolean, nullable=False)
    
    game_configuration = relationship("GameConfiguration", back_populates="end_condition_associations")
    end_condition = relationship("EndCondition")


class GameConfigurationHaveCriterion(Base):
    """
    Represents the GAME_CONFIGURATION_HAVE_CRITERION join table.
    """
    __tablename__ = 'GAME_CONFIGURATION_HAVE_CRITERION'
    id_game_configuration = Column(Integer, ForeignKey('GAME_CONFIGURATION.id'), primary_key=True)
    id_success_criterion = Column(Integer, ForeignKey('SUCCESS_CRITERION.id'), primary_key=True)
    is_revealed = Column(Boolean, nullable=False)
    weight = Column(Float(precision=5, asdecimal=True), nullable=True)

    game_configuration = relationship("GameConfiguration", back_populates="success_criterion_associations")
    success_criterion = relationship("SuccessCriterion")


class PromptHistory(Base):
    """
    Represents the PROMPT_HISTORY table.
    """
    __tablename__ = 'PROMPT_HISTORY'
    id = Column(Integer, primary_key=True)
    id_game_configuration = Column(Integer, ForeignKey('GAME_CONFIGURATION.id'), nullable=False)
    initial_prompt = Column(Text, nullable=False)
    generation_date = Column(DateTime, default=datetime.now)
    
    game_configuration = relationship("GameConfiguration", back_populates="prompt_histories")


class GameConfigurationFactory:
    """
    A factory to create and configure a new game session (GameConfiguration).
    
    This class encapsulates the logic for:
    - Randomly selecting a world.
    - Presenting a selection of rules.
    - Randomly selecting success criteria and setting their visibility.
    - Selecting an end condition.
    - Persisting the final configuration to the database.
    """

    def __init__(self, session: Session):
        self.session = session

    def get_random_world(self) -> World:
        """Returns a random world from the database."""
        all_worlds = self.session.query(World).all()
        return random.choice(all_worlds) if all_worlds else None

    def get_rule_selection(self, count: int = 10) -> list[Rule]:
        """Returns a list of rules for the user to choose from."""
        return self.session.query(Rule).limit(count).all()

    def get_all_criteria(self) -> list[SuccessCriterion]:
        """Returns all success criteria."""
        return self.session.query(SuccessCriterion).all()

    def get_all_end_conditions(self) -> list[EndCondition]:
        """Returns all end conditions."""
        return self.session.query(EndCondition).all()

    def create_configuration_for_each_world(self, min_players=2, max_players=5):
        """
        Generates one game configuration for each world available in the database.
        Returns a list of the newly created configurations.
        """
        all_worlds = self.session.query(World).all()
        if not all_worlds:
            print("Warning: No worlds found in the database. No configurations will be created.")
            return []
        
        print(f"Found {len(all_worlds)} worlds. Generating one configuration for each...")
        
        new_configurations = []
        for world in all_worlds:
            player_count = random.randint(min_players, max_players)
            new_config = self._build_single_configuration(world, player_count)
            self.session.add(new_config)
            new_configurations.append(new_config)
            print(f"  - Prepared configuration for world: {world.period}")

        self.session.commit()
        print(f"Successfully created and saved {len(new_configurations)} new configurations.")
        return new_configurations

    def _build_single_configuration(self, world: World, player_count: int) -> GameConfiguration:
        """
        Builds a single GameConfiguration object without committing it.
        """
        # --- Select Rules (1 to 10) ---
        all_rules = self.session.query(Rule).all()
        num_rules_to_select = random.randint(3, min(10, len(all_rules))) if all_rules else 0
        selected_rules = random.sample(all_rules, num_rules_to_select)

        # --- Select End Conditions (1 to 3) ---
        all_end_conditions = self.get_all_end_conditions()
        num_end_cond_to_select = random.randint(3, min(3, len(all_end_conditions))) if all_end_conditions else 0
        selected_end_conditions = random.sample(all_end_conditions, num_end_cond_to_select)

        # --- Select Criteria (6 to 20) ---
        all_criteria = self.get_all_criteria()
        num_available = len(all_criteria)
        if num_available < 6:
            num_to_select = num_available
        else:
            actual_upper_bound = min(num_available, 20)
            num_to_select = random.randint(6, actual_upper_bound)
        criteria_list = random.sample(all_criteria, num_to_select) if num_available > 0 else []

        # --- Create and populate GameConfiguration object ---
        new_config = GameConfiguration(
            id_world=world.id,
            player_count=player_count,
            n_rules=len(selected_rules),
            n_end_condition=len(selected_end_conditions),
            n_criterion=len(criteria_list)
        )

        # --- Associate selected items ---
        new_config.rules.extend(selected_rules)

        for end_cond in selected_end_conditions:
            end_condition_assoc = GameConfigurationHaveEndCondition(
                end_condition=end_cond,
                is_revealed=True 
            )
            new_config.end_condition_associations.append(end_condition_assoc)

        if criteria_list:
            num_visible = len(criteria_list) // 3
            random.shuffle(criteria_list)
            for i, criterion in enumerate(criteria_list):
                criterion_assoc = GameConfigurationHaveCriterion(
                    success_criterion=criterion,
                    is_revealed=(i < num_visible)
                )
                new_config.success_criterion_associations.append(criterion_assoc)
        
        return new_config

    def create_configuration(
        self,
        player_count: int,
        selected_world: World
    ) -> GameConfiguration:
        """
        Creates, saves, and returns a single new GameConfiguration.
        (This method is now a simple wrapper for testing or single creation).
        """
        new_config = self._build_single_configuration(selected_world, player_count)
        self.session.add(new_config)
        self.session.commit()
        return new_config
