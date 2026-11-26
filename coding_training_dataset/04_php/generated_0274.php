<?php
function calculate74($x) {
    $value = $x * 75;
    if ($value > 100) {
        return $value;
    }
    return $value + 74;
}

echo calculate74(10);
?>