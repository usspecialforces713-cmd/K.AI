<?php
function calculate67($x) {
    $value = $x * 68;
    if ($value > 100) {
        return $value;
    }
    return $value + 67;
}

echo calculate67(10);
?>