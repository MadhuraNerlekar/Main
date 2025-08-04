"""
Name matching utility for fuzzy matching employee names across different systems.
"""

import logging
from typing import List, Dict, Any, Optional
from fuzzywuzzy import fuzz, process


class NameMatcher:
    """Utility class for fuzzy matching employee names across systems."""
    
    def __init__(self, team_members: List[Dict[str, Any]]):
        """
        Initialize the name matcher with team member data.
        
        Args:
            team_members: List of team member dictionaries with name variations
        """
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # Build a mapping of all name variations to canonical names
        self.name_mapping = {}
        self.canonical_names = {}
        
        for member in team_members:
            canonical_name = member['name']
            variations = member.get('variations', [])
            
            # Add the canonical name itself
            self.name_mapping[canonical_name.lower()] = canonical_name
            self.canonical_names[canonical_name] = member
            
            # Add all variations
            for variation in variations:
                self.name_mapping[variation.lower()] = canonical_name
        
        self.logger.info(f"Initialized name matcher with {len(self.canonical_names)} team members")
    
    def match_name(self, input_name: str, target_name: str, threshold: int = 80) -> bool:
        """
        Check if an input name matches a target name using fuzzy matching.
        
        Args:
            input_name: Name to match (from API responses)
            target_name: Target canonical name
            threshold: Minimum similarity score (0-100)
            
        Returns:
            True if names match above threshold
        """
        if not input_name or not target_name:
            return False
        
        # Normalize names
        input_clean = self._normalize_name(input_name)
        target_clean = self._normalize_name(target_name)
        
        # Exact match after normalization
        if input_clean == target_clean:
            return True
        
        # Check against known variations
        canonical_input = self.name_mapping.get(input_clean.lower())
        if canonical_input and canonical_input.lower() == target_name.lower():
            return True
        
        # Fuzzy matching
        similarity = fuzz.ratio(input_clean, target_clean)
        
        # Also try token sort ratio for names with different word orders
        token_similarity = fuzz.token_sort_ratio(input_clean, target_clean)
        
        # Use the higher of the two scores
        best_score = max(similarity, token_similarity)
        
        if best_score >= threshold:
            self.logger.debug(f"Fuzzy match: '{input_name}' -> '{target_name}' (score: {best_score})")
            return True
        
        return False
    
    def find_best_match(self, input_name: str, threshold: int = 70) -> Optional[str]:
        """
        Find the best matching canonical name for an input name.
        
        Args:
            input_name: Name to match
            threshold: Minimum similarity score
            
        Returns:
            Best matching canonical name or None if no good match
        """
        if not input_name:
            return None
        
        input_clean = self._normalize_name(input_name)
        
        # Check direct mapping first
        canonical = self.name_mapping.get(input_clean.lower())
        if canonical:
            return canonical
        
        # Fuzzy search against all canonical names
        canonical_names = list(self.canonical_names.keys())
        match = process.extractOne(
            input_clean,
            canonical_names,
            scorer=fuzz.token_sort_ratio
        )
        
        if match and match[1] >= threshold:
            self.logger.debug(f"Best match: '{input_name}' -> '{match[0]}' (score: {match[1]})")
            return match[0]
        
        return None
    
    def _normalize_name(self, name: str) -> str:
        """
        Normalize a name for comparison.
        
        Args:
            name: Raw name string
            
        Returns:
            Normalized name
        """
        if not name:
            return ""
        
        # Convert to lowercase and strip whitespace
        normalized = name.strip().lower()
        
        # Remove common prefixes/suffixes
        prefixes = ['mr.', 'mrs.', 'ms.', 'dr.', 'prof.']
        suffixes = ['jr.', 'sr.', 'ii', 'iii', 'iv']
        
        words = normalized.split()
        
        # Remove prefixes
        if words and words[0] in prefixes:
            words = words[1:]
        
        # Remove suffixes
        if words and words[-1] in suffixes:
            words = words[:-1]
        
        # Remove punctuation and extra spaces
        cleaned = ' '.join(words)
        cleaned = ''.join(char for char in cleaned if char.isalnum() or char.isspace())
        
        # Normalize multiple spaces to single space
        cleaned = ' '.join(cleaned.split())
        
        return cleaned
    
    def get_all_variations(self, canonical_name: str) -> List[str]:
        """
        Get all known variations for a canonical name.
        
        Args:
            canonical_name: Canonical team member name
            
        Returns:
            List of all known variations
        """
        if canonical_name not in self.canonical_names:
            return [canonical_name]
        
        member = self.canonical_names[canonical_name]
        variations = [canonical_name] + member.get('variations', [])
        
        return list(set(variations))  # Remove duplicates
    
    def add_variation(self, canonical_name: str, variation: str):
        """
        Add a new name variation dynamically.
        
        Args:
            canonical_name: Canonical team member name
            variation: New variation to add
        """
        if canonical_name in self.canonical_names:
            self.name_mapping[variation.lower()] = canonical_name
            self.logger.info(f"Added variation '{variation}' for '{canonical_name}'")
    
    def get_match_report(self, names_to_check: List[str]) -> Dict[str, Any]:
        """
        Generate a report of name matching results for debugging.
        
        Args:
            names_to_check: List of names to analyze
            
        Returns:
            Dictionary with matching statistics and details
        """
        report = {
            'total_names': len(names_to_check),
            'matched': 0,
            'unmatched': [],
            'matches': {},
            'confidence_distribution': {'high': 0, 'medium': 0, 'low': 0}
        }
        
        for name in names_to_check:
            best_match = self.find_best_match(name, threshold=50)  # Lower threshold for analysis
            
            if best_match:
                # Calculate confidence level
                canonical_names = list(self.canonical_names.keys())
                match_result = process.extractOne(
                    self._normalize_name(name),
                    canonical_names,
                    scorer=fuzz.token_sort_ratio
                )
                
                score = match_result[1] if match_result else 0
                
                if score >= 90:
                    confidence = 'high'
                elif score >= 70:
                    confidence = 'medium'
                else:
                    confidence = 'low'
                
                report['matched'] += 1
                report['matches'][name] = {
                    'canonical_name': best_match,
                    'confidence': confidence,
                    'score': score
                }
                report['confidence_distribution'][confidence] += 1
            else:
                report['unmatched'].append(name)
        
        return report